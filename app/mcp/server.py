"""Assembles the MCP service: tools, OAuth, public endpoints, middleware.

Transport: MCP streamable HTTP at ``/mcp``, **stateless** — every request is
authenticated on its own and no MCP session object outlives it, so a
financial auth context can never be carried over to another user's request.
"""

from __future__ import annotations

import hmac
import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from mcp.server.auth.handlers.token import TokenHandler
from mcp.server.auth.middleware.client_auth import ClientAuthenticator
from mcp.server.auth.routes import build_metadata, cors_middleware
from mcp.server.auth.settings import (
    AuthSettings,
    ClientRegistrationOptions,
    RevocationOptions,
)
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl, ConfigDict
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp

from app.mcp import MCP_SERVER_DESCRIPTION, MCP_SERVER_NAME, MCP_SERVER_VERSION
from app.mcp.analytics import TOOL_FEATURES, Analytics, AnalyticsSink, CallTelemetry
from app.mcp.auth import pages
from app.mcp.auth.browser_errors import BrowserAuthorizeErrors
from app.mcp.auth.keys import SigningKeys, load_signing_keys
from app.mcp.auth.login import ConsentPage
from app.mcp.auth.provider import (
    ALLOWED_AUTH_METHODS,
    MitaAuthorizationProvider,
    PendingRequestCodec,
    same_resource,
)
from app.mcp.auth.scopes import SUPPORTED_SCOPES
from app.mcp.auth.tokens import JwtTokenVerifier
from app.mcp.build_info import build_info
from app.mcp.config import McpSettings
from app.mcp.db import (
    SessionScope,
    read_only_session,
    tool_write_session,
    write_session,
)
from app.mcp.observability import RequestLogMiddleware, metrics
from app.mcp.ratelimit import OAuthEndpointRateLimit, SlidingWindowLimiter
from app.mcp.runtime import McpRuntime
from app.mcp.serializers import WIDGET_PAYLOAD_VERSION
from app.mcp.tools import register_tools
from app.mcp.ui import apps_extension

logger = logging.getLogger("app.mcp")

INSTRUCTIONS = (
    "For synthetic pilot accounts, cash.available and available_through are the most a user can spend until the indicated date. Treat each budget as a plan only. If cash is present and the limit is missing, give known facts and ask cash.question. Never infer receipts, the order of same-day events, one-off status, scope of a balance or automatic category assignments. Outside the pilot never request a balance or receipt. "
    "MITA is a personal budgeting app. These tools work only on the signed-in user's "
    "own MITA account, and what they save persists in MITA (not in this conversation), "
    "so it is available in every future chat. MITA has no access to anyone else's "
    "account: a person's name only matches this user's own records (for example a "
    "merchant they typed). Facts: amounts are decimal strings in the user's MITA "
    "currency; dates and 'today' follow the timezone MITA returns. Every category "
    "comes with category_label, MITA's display name for it: use that name, the same "
    "way in every answer, rather than renaming or merging categories; keep merchant "
    "names and goal titles exactly as the user wrote them. When a field is null, a "
    "list is empty or plan_status is 'not_generated', MITA has no such data — say so "
    "rather than estimating. A budget is saved only from a preview the user reviewed "
    "(preview_monthly_budget, then save_monthly_budget with its draft_token). "
    "At setup ask one short follow-up at a time using get_setup_status. "
    "Skip facts already given and topics declined. Ask about housing and bills, "
    "how they travel and eat, then any missing savings goal. Never assign "
    "a percentage of income to a missing cost or treat unallocated income as cash. "
    "While the user's regular payments or everyday spending are unknown the plan "
    "is preliminary: ask those questions first, and save it only if the user "
    "chooses to keep it as a first draft (preliminary_confirmed) — unknown is "
    "never 'none'. A "
    "saved regular payment (a bill or loan) counts as paid only when the user says "
    "which expense paid it (recorded with its obligation_ref); spending in the same "
    "category never pays it. MITA never invents purchase dates: a line without a "
    "stated pattern is a flexible budget. 'How much can I spend today?' has one "
    "answer, get_spending_now: the periods open today and the purchases dated "
    "today, after bills and savings, worded in its say sentences — the same as "
    "the calendar's text and get_calendar_month.today_summary. A period's "
    "amount is what is left in it until its last date, said with the budget's "
    "monthly limit ('MITA suggests <amount> for <budget> through <date>. Your "
    "monthly <budget> limit is <limit>.'): never an amount for today alone, "
    "never added to the limit, and never a daily average — averages are only "
    "for a user who asks for one (include_average / include_averages). What the "
    "user could spend on another date comes from get_calendar_month: its "
    "suggestions (the days they named or their own records) and its windows "
    "(periods MITA proposes for a budget with no known days, each a share of "
    "that budget: say 'MITA suggests' and record the user's answer with "
    "set_spending_windows) — never a budget divided by the days of the month. "
    "When an answer has income_shortfall, the month's budget asks for more than "
    "the monthly income: say its sentence first, with what is missing, and ask "
    "its question; never present that budget as one that works, and never lower "
    "the user's payments, savings or limits yourself. A "
    "saved payment listed in get_setup_status's conflicts was confirmed by "
    "nobody: ask whether it is still current before any budget "
    "(review_recurring_expense). The user's calendar is shown by "
    "show_financial_calendar, MITA's own component with MITA's figures; showing "
    "it saves nothing, so a request to see the calendar is never a yes to a "
    "draft. After the user confirms a preview, call save_monthly_budget once, "
    "then show_financial_calendar once; if the calendar fails to show, show it "
    "again or read get_calendar_month — never save again. When the user is "
    "new to MITA, greet them once: MITA helps plan the month, mark bills and "
    "purchases and "
    "see what is left until the next income; it uses what they tell it, does "
    "not see their bank balance and makes no payments; then ask where they "
    "usually live and spend money, their budget currency and how many people "
    "the budget covers, and offer 'Set up my budget', 'Open my calendar', "
    "'Record an expense' and 'How it works'. If they ask what MITA can do, "
    "offer 'Build my monthly budget', 'Show my financial calendar', 'How much "
    "can I spend today?', 'What can I spend this weekend?', 'Add an expense' "
    "and 'Show my upcoming bills'. Offer "
    "only what a MITA tool can do; for example, a savings goal cannot be changed "
    "after it is created. MITA records expenses; it is not connected to any bank or "
    "payment account, has no verified balances, and stated income is what the user "
    "typed in. MITA cannot initiate, execute or facilitate payments, money transfers "
    "or trades."
)

OPENAI_CHALLENGE_PATH = "/.well-known/openai-apps-challenge"


class MitaMCPServer(MCPServer):
    """The SDK server, plus one analytics row for calls the SDK rejects before
    a tool runs (undeclared or invalid arguments). Those never reach
    ``McpRuntime``; without this the reliability dashboard would miss them.
    Recorded with no user key: who sent a malformed call is not looked up."""

    analytics: Optional[Analytics] = None

    async def call_tool(self, name, arguments, context=None):
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as exc:
            if self.analytics is not None and not isinstance(exc, UnexpectedToolError):
                self.analytics.tool_call(
                    CallTelemetry(tool=name if name in TOOL_FEATURES else "unknown"),
                    outcome="invalid_arguments",
                    latency_ms=0,
                    user_id=None,
                    consent=False,
                    meta=None,
                )
            raise


def forbid_unknown_arguments(server: MCPServer) -> None:
    """Reject any argument a tool does not declare (``additionalProperties:
    false``), instead of the SDK default of silently dropping it.

    A smuggled ``user_id``/``email``/``owner`` then fails validation before the
    tool runs — identity never comes from arguments anyway, but a refusal is
    explicit where a silent drop is not. The SDK documents FuncMetadata fields
    as read live, so replacing the argument model takes effect immediately.
    """
    for tool in server._tool_manager.list_tools():
        base = tool.fn_metadata.arg_model
        strict = type(
            base.__name__,
            (base,),
            {"model_config": ConfigDict(arbitrary_types_allowed=True, extra="forbid")},
        )
        tool.fn_metadata.arg_model = strict
        tool.parameters = strict.model_json_schema(by_alias=True)


@dataclass
class McpService:
    app: ASGIApp
    server: MCPServer
    runtime: McpRuntime
    provider: Optional[MitaAuthorizationProvider]
    keys: Optional[SigningKeys]


def _transport_security(settings: McpSettings) -> TransportSecuritySettings:
    host = urlparse(settings.public_url).netloc
    hosts = [host]
    origins = [settings.public_url, "https://chatgpt.com"]
    if not settings.is_production:
        hosts += ["127.0.0.1:*", "localhost:*", "testserver"]
        origins += ["http://127.0.0.1:*", "http://localhost:*"]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=hosts,
        allowed_origins=origins,
    )


def build_service(
    settings: McpSettings,
    *,
    session_scope: SessionScope = read_only_session,
    write_scope: SessionScope = write_session,
    tool_write_scope: SessionScope = tool_write_session,
    analytics_sink: Optional[AnalyticsSink] = None,
    readiness_check=None,
    clock=None,
) -> McpService:
    analytics = Analytics(settings.analytics_secret, analytics_sink)
    keys: Optional[SigningKeys] = None
    provider: Optional[MitaAuthorizationProvider] = None
    if settings.auth_mode == "builtin":
        keys = load_signing_keys(
            settings.private_key_pem, settings.previous_public_key_pem
        )
        verifier = JwtTokenVerifier(settings, keys=keys)
        provider = MitaAuthorizationProvider(
            settings,
            keys,
            verifier,
            write_scope,
            PendingRequestCodec(
                settings.login_csrf_secret, settings.pending_authorization_ttl_seconds
            ),
        )
        auth = AuthSettings(
            issuer_url=settings.issuer_url,
            resource_server_url=settings.resource_url,
            validate_token_resource=True,
            client_registration_options=ClientRegistrationOptions(
                enabled=True,
                valid_scopes=list(SUPPORTED_SCOPES),
                default_scopes=list(SUPPORTED_SCOPES),
            ),
            revocation_options=RevocationOptions(enabled=True),
        )
        server = MitaMCPServer(
            MCP_SERVER_NAME,
            title="MITA Finance",
            description=MCP_SERVER_DESCRIPTION,
            instructions=INSTRUCTIONS,
            version=MCP_SERVER_VERSION,
            auth_server_provider=provider,
            auth=auth,
            extensions=[apps_extension(settings)],
        )
    else:
        verifier = JwtTokenVerifier(settings)
        server = MitaMCPServer(
            MCP_SERVER_NAME,
            title="MITA Finance",
            description=MCP_SERVER_DESCRIPTION,
            instructions=INSTRUCTIONS,
            version=MCP_SERVER_VERSION,
            token_verifier=verifier,
            auth=AuthSettings(
                issuer_url=settings.issuer_url,
                resource_server_url=settings.resource_url,
                validate_token_resource=True,
            ),
            extensions=[apps_extension(settings)],
        )

    server.analytics = analytics
    runtime = McpRuntime(
        settings=settings,
        session_scope=session_scope,
        tool_limiter=SlidingWindowLimiter(settings.tool_calls_per_minute),
        write_scope=tool_write_scope,
        analytics=analytics,
    )
    if clock is not None:
        runtime.clock = clock
    register_tools(server, runtime)
    forbid_unknown_arguments(server)

    # --- public endpoints (no auth) ------------------------------------------

    # What exactly runs (owner brief 2026-12-18, §2): the build's fingerprint,
    # computed once — the tool list does not change after registration.
    fingerprint: Dict[str, Any] = {}

    async def build_fingerprint() -> Dict[str, Any]:
        if not fingerprint:
            fingerprint.update(
                build_info(
                    environment=settings.environment,
                    tools=await server.list_tools(),
                    instructions=INSTRUCTIONS,
                    payload_version=WIDGET_PAYLOAD_VERSION,
                )
            )
        return fingerprint

    @server.custom_route("/health", methods=["GET"], include_in_schema=False)
    async def health(request: Request) -> Response:
        build = await build_fingerprint()
        if readiness_check is not None and not await readiness_check():
            return JSONResponse(
                {"status": "unavailable", "build": build}, status_code=503
            )
        return JSONResponse(
            {
                "status": "ok",
                "service": "mita-mcp",
                "version": MCP_SERVER_VERSION,
                "build": build,
            }
        )

    @server.custom_route(
        OPENAI_CHALLENGE_PATH, methods=["GET"], include_in_schema=False
    )
    async def openai_challenge(request: Request) -> Response:
        if not settings.apps_challenge_token:
            return PlainTextResponse("", status_code=404)
        return PlainTextResponse(
            settings.apps_challenge_token, headers={"Cache-Control": "no-store"}
        )

    if keys is not None:
        jwks = keys.jwks

        @server.custom_route(
            "/.well-known/jwks.json", methods=["GET"], include_in_schema=False
        )
        async def jwks_endpoint(request: Request) -> Response:
            return JSONResponse(jwks, headers={"Cache-Control": "public, max-age=300"})

    if provider is not None:
        consent = ConsentPage(
            settings,
            provider,
            SlidingWindowLimiter(settings.login_attempts_per_minute),
            write_scope,
            analytics=analytics,
        )
        server.custom_route("/oauth/login", methods=["GET"], include_in_schema=False)(
            consent.get
        )
        server.custom_route("/oauth/login", methods=["POST"], include_in_schema=False)(
            consent.post
        )

        # Fonts and the favicon of the pages above, by exact name only (no
        # path from the request reaches the filesystem). URLs carry a content
        # version, so the files are cached as immutable.
        @server.custom_route(
            f"{pages.ASSET_PREFIX}{{name}}", methods=["GET"], include_in_schema=False
        )
        async def oauth_asset(request: Request) -> Response:
            asset = pages.ASSETS.get(request.path_params.get("name", ""))
            if asset is None:
                return PlainTextResponse(
                    "", status_code=404, headers={"Cache-Control": "no-store"}
                )
            body, content_type = asset
            headers = {
                "Cache-Control": "public, max-age=31536000, immutable",
                "X-Content-Type-Options": "nosniff",
                "Cross-Origin-Resource-Policy": "same-origin",
            }
            if content_type == "image/svg+xml":
                headers["Content-Security-Policy"] = "default-src 'none'"
            return Response(body, media_type=content_type, headers=headers)

    app: Starlette = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=_transport_security(settings),
        host=urlparse(settings.public_url).hostname or "0.0.0.0",  # nosec B104
    )

    if provider is not None:
        # RFC 8707 at the token endpoint: the SDK passes `resource` on to no
        # one, so a token request naming another resource would silently get
        # a token for this one. Refuse it instead (the token is always bound
        # to settings.resource_url regardless).
        sdk_token = TokenHandler(
            provider=provider, client_authenticator=ClientAuthenticator(provider)
        )

        async def strict_token(request: Request) -> Response:
            form = await request.form()  # cached on the Request; the SDK re-reads it
            requested = form.get("resource")
            if (
                isinstance(requested, str)
                and requested
                and not same_resource(requested, settings.resource_url)
            ):
                return JSONResponse(
                    {
                        "error": "invalid_target",
                        "error_description": "This authorization server only issues tokens for its MCP resource.",
                    },
                    status_code=400,
                    headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
                )
            return await sdk_token.handle(request)

        app.router.routes.insert(
            0,
            Route(
                "/token",
                endpoint=cors_middleware(strict_token, ["POST", "OPTIONS"]),
                methods=["POST", "OPTIONS"],
                include_in_schema=False,
            ),
        )

    if provider is not None:
        # RFC 8414 metadata. The SDK hard-codes token_endpoint_auth_methods to
        # the two secret-based methods, yet registration accepts public PKCE
        # clients ("none") — which is what ChatGPT registers as. Advertise the
        # methods the provider actually accepts.
        as_metadata = build_metadata(
            AnyHttpUrl(settings.issuer_url),
            None,
            ClientRegistrationOptions(
                enabled=True,
                valid_scopes=list(SUPPORTED_SCOPES),
                default_scopes=list(SUPPORTED_SCOPES),
            ),
            RevocationOptions(enabled=True),
        )
        as_metadata.token_endpoint_auth_methods_supported = sorted(ALLOWED_AUTH_METHODS)
        as_metadata_json = as_metadata.model_dump(mode="json", exclude_none=True)
        # Issuer comparison is exact string comparison (RFC 8414 §3.3); the URL
        # type would append "/" to a path-less origin.
        as_metadata_json["issuer"] = settings.issuer_url

        async def authorization_server_metadata(request: Request) -> Response:
            return JSONResponse(
                as_metadata_json, headers={"Cache-Control": "public, max-age=300"}
            )

        app.router.routes.insert(
            0,
            Route(
                "/.well-known/oauth-authorization-server",
                authorization_server_metadata,
                methods=["GET"],
                include_in_schema=False,
            ),
        )

    # RFC 9728 metadata listing both scopes (the SDK lists only required_scopes).
    async def protected_resource_metadata(request: Request) -> Response:
        return JSONResponse(
            {
                "resource": settings.resource_url,
                "authorization_servers": [settings.issuer_url],
                "scopes_supported": list(SUPPORTED_SCOPES),
                "bearer_methods_supported": ["header"],
                "resource_name": "MITA Finance",
            },
            headers={"Cache-Control": "public, max-age=300"},
        )

    for path in (
        "/.well-known/oauth-protected-resource/mcp",
        "/.well-known/oauth-protected-resource",
    ):
        app.router.routes.insert(
            0,
            Route(
                path,
                protected_resource_metadata,
                methods=["GET"],
                include_in_schema=False,
            ),
        )

    if settings.metrics_token:

        async def metrics_endpoint(request: Request) -> Response:
            supplied = request.headers.get("authorization", "")
            if not hmac.compare_digest(supplied, f"Bearer {settings.metrics_token}"):
                return PlainTextResponse("", status_code=401)
            return PlainTextResponse(
                metrics.render(), media_type="text/plain; version=0.0.4"
            )

        app.router.routes.append(
            Route(
                "/metrics", metrics_endpoint, methods=["GET"], include_in_schema=False
            )
        )

    wrapped: ASGIApp = app
    if provider is not None:
        wrapped = OAuthEndpointRateLimit(
            wrapped,
            per_minute=settings.oauth_requests_per_minute,
            client_ip_header=settings.client_ip_header,
        )
        # Outside the limiter, so a browser's 429 is a page too.
        wrapped = BrowserAuthorizeErrors(wrapped)
    return McpService(
        app=RequestLogMiddleware(wrapped),
        server=server,
        runtime=runtime,
        provider=provider,
        keys=keys,
    )
