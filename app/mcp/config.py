"""Environment configuration for the MCP service.

Kept separate from ``app.core.config.Settings`` on purpose: the MCP service has
its own secrets (signing key, CSRF secret) and must not need the API's
``OPENAI_API_KEY`` or SMTP settings to start. It still imports
``app.core.config`` indirectly for ``DATABASE_URL``.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Literal, Tuple
from urllib.parse import urlparse

AuthMode = Literal["builtin", "external"]

# Redirect URIs ChatGPT uses (developers.openai.com/apps-sdk/build/auth).
# An entry ending in "/" admits exactly one [A-Za-z0-9_-] path segment after
# it (ChatGPT's per-connection callback id); other entries match exactly.
# See app/mcp/auth/redirects.py.
DEFAULT_ALLOWED_REDIRECT_PREFIXES: Tuple[str, ...] = (
    "https://chatgpt.com/connector/oauth/",
    "https://chatgpt.com/connector_platform_oauth_redirect",
)

# Deployed environments get identical strictness: HTTPS-only public URL and
# redirect allow-list, and no localhost/test Host allowances. Staging is a
# rehearsal of production, not a relaxed mode.
PRODUCTION_ENVIRONMENTS = {"production", "prod", "staging"}
# The environments OpenAI's directory talks to (submission, review, users).
SUBMITTED_ENVIRONMENTS = {"production", "prod"}
# Lists of hops, not one address: never a client-address header (on Railway
# the last X-Forwarded-For hop is an edge address that changes per request).
FORWARDING_CHAINS = {"x-forwarded-for", "forwarded"}


class McpConfigError(ValueError):
    """Raised when the MCP service is misconfigured; startup must fail."""


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _int_env(name: str, default: int) -> int:
    raw = _env(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise McpConfigError(f"{name} must be an integer") from exc
    if value <= 0:
        raise McpConfigError(f"{name} must be positive")
    return value


def _multiline_env(name: str) -> str:
    """PEM values pasted into Railway often arrive with literal ``\\n``."""
    value = os.environ.get(name, "")
    if "\\n" in value and "\n" not in value:
        value = value.replace("\\n", "\n")
    return value.strip()


@dataclass(frozen=True)
class McpSettings:
    environment: str
    public_url: str
    auth_mode: AuthMode
    # Built-in authorization server
    private_key_pem: str = ""
    previous_public_key_pem: str = ""
    login_csrf_secret: str = ""
    # HMAC key binding OAuth grants to users.password_hash (auth/fingerprint.py).
    # Independent of the CSRF secret: rotating it revokes every ChatGPT grant.
    grant_fingerprint_secret: str = ""
    # Keys for opaque transaction references, signed budget drafts and list
    # cursors (app/mcp/crypto.py). Rotating it only invalidates outstanding
    # references/drafts, which are short-lived.
    data_secret: str = ""
    # HMAC key for pseudonymous analytics identifiers (app/mcp/analytics).
    # Must stay stable: rotating it splits every user's history in two.
    analytics_secret: str = ""
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_seconds: int = 30 * 24 * 3600
    authorization_code_ttl_seconds: int = 300
    pending_authorization_ttl_seconds: int = 600
    allowed_redirect_prefixes: Tuple[str, ...] = DEFAULT_ALLOWED_REDIRECT_PREFIXES
    # External authorization server (resource-server-only mode)
    external_issuer: str = ""
    external_jwks_url: str = ""
    external_user_claim: str = "https://mitafinance.com/user_id"
    # Publication
    apps_challenge_token: str = ""
    support_url: str = ""
    # MITA's published pages: the terms a person agrees to when they create an
    # account, and the privacy policy. Both or neither; without them the page
    # says nothing about either (auth/pages.py). Production has to have them.
    terms_url: str = ""
    privacy_url: str = ""
    metrics_token: str = ""
    # Dedicated origin for MITA's UI components in ChatGPT (`_meta.ui.domain`
    # on the ui:// resource; app/mcp/ui). OpenAI requires one, unique to the
    # app, at submission; unset, ChatGPT renders the components on its shared
    # sandbox origin, which is what a developer-mode connector uses.
    widget_domain: str = ""
    # Abuse controls
    tool_calls_per_minute: int = 60
    login_attempts_per_minute: int = 10
    registrations_per_hour: int = 5
    oauth_requests_per_minute: int = 30
    # The header the proxy in front writes the client's address into, over
    # whatever the client sent: X-Real-IP on Railway's HTTP edge. Per-IP limits
    # count by it (app/mcp/ratelimit.py). Empty when the service is reached
    # directly: they then count by the TCP connection's address.
    client_ip_header: str = "x-real-ip"

    @property
    def is_production(self) -> bool:
        return self.environment in PRODUCTION_ENVIRONMENTS

    @property
    def resource_url(self) -> str:
        """RFC 8707 resource identifier — also the access-token audience."""
        return f"{self.public_url}/mcp"

    @property
    def issuer_url(self) -> str:
        if self.auth_mode == "external":
            return self.external_issuer
        return self.public_url

    @property
    def resource_metadata_url(self) -> str:
        return f"{self.public_url}/.well-known/oauth-protected-resource/mcp"


def _normalize_public_url(raw: str, *, production: bool) -> str:
    if not raw:
        raise McpConfigError(
            "MCP_PUBLIC_URL is required (e.g. https://mcp.example.com)"
        )
    parsed = urlparse(raw)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise McpConfigError("MCP_PUBLIC_URL must be an absolute http(s) URL")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise McpConfigError("MCP_PUBLIC_URL must be an origin without path or query")
    if production and parsed.scheme != "https":
        raise McpConfigError("MCP_PUBLIC_URL must use https in production")
    return f"{parsed.scheme}://{parsed.netloc}"


def load_settings() -> McpSettings:
    environment = _env("ENVIRONMENT", "development").lower()
    production = environment in PRODUCTION_ENVIRONMENTS
    public_url = _normalize_public_url(_env("MCP_PUBLIC_URL"), production=production)

    auth_mode = _env("MCP_AUTH_MODE", "builtin").lower()
    if auth_mode not in ("builtin", "external"):
        raise McpConfigError("MCP_AUTH_MODE must be 'builtin' or 'external'")

    prefixes_raw = _env("MCP_OAUTH_ALLOWED_REDIRECT_PREFIXES")
    prefixes = (
        tuple(p.strip() for p in prefixes_raw.split(",") if p.strip())
        if prefixes_raw
        else DEFAULT_ALLOWED_REDIRECT_PREFIXES
    )
    for prefix in prefixes:
        parsed = urlparse(prefix)
        local = parsed.hostname in {"localhost", "127.0.0.1"}
        if parsed.scheme != "https" and not (local and not production):
            raise McpConfigError(
                "MCP_OAUTH_ALLOWED_REDIRECT_PREFIXES entries must be https "
                "(http://localhost is accepted outside production only)"
            )

    settings = McpSettings(
        environment=environment,
        public_url=public_url,
        auth_mode=auth_mode,  # type: ignore[arg-type]
        private_key_pem=_multiline_env("MCP_OAUTH_PRIVATE_KEY"),
        previous_public_key_pem=_multiline_env("MCP_OAUTH_PREVIOUS_PUBLIC_KEY"),
        login_csrf_secret=_env("MCP_LOGIN_CSRF_SECRET"),
        grant_fingerprint_secret=_env("MCP_GRANT_FINGERPRINT_SECRET"),
        data_secret=_env("MCP_DATA_SECRET"),
        analytics_secret=_env("MCP_ANALYTICS_SECRET"),
        access_token_ttl_seconds=_int_env("MCP_ACCESS_TOKEN_TTL_SECONDS", 900),
        refresh_token_ttl_seconds=_int_env(
            "MCP_REFRESH_TOKEN_TTL_SECONDS", 30 * 24 * 3600
        ),
        allowed_redirect_prefixes=prefixes,
        external_issuer=_env("MCP_EXTERNAL_ISSUER"),
        external_jwks_url=_env("MCP_EXTERNAL_JWKS_URL"),
        external_user_claim=_env(
            "MCP_EXTERNAL_USER_CLAIM", "https://mitafinance.com/user_id"
        ),
        apps_challenge_token=_env("OPENAI_APPS_CHALLENGE_TOKEN"),
        support_url=_env("MCP_SUPPORT_URL"),
        terms_url=_env("MCP_TERMS_URL"),
        privacy_url=_env("MCP_PRIVACY_URL"),
        metrics_token=_env("MCP_METRICS_TOKEN"),
        # An origin, as _meta.ui.domain expects: no trailing slash.
        widget_domain=_env("MCP_WIDGET_DOMAIN").rstrip("/"),
        tool_calls_per_minute=_int_env("MCP_TOOL_CALLS_PER_MINUTE", 60),
        login_attempts_per_minute=_int_env("MCP_LOGIN_ATTEMPTS_PER_MINUTE", 10),
        registrations_per_hour=_int_env("MCP_REGISTRATIONS_PER_HOUR", 5),
        oauth_requests_per_minute=_int_env("MCP_OAUTH_REQUESTS_PER_MINUTE", 30),
        client_ip_header=_env("MCP_CLIENT_IP_HEADER", "x-real-ip").lower(),
    )
    validate_settings(settings)
    if settings.client_ip_header and _env("RAILWAY_TCP_PROXY_PORT"):
        # Railway sets this when the service has a TCP proxy: raw connections
        # from the internet that never pass the HTTP edge, so the client could
        # write the client-address header itself and pick its own bucket.
        raise McpConfigError(
            "The service has a Railway TCP proxy: requests through it bypass the "
            f"HTTP edge, which is what makes {settings.client_ip_header} "
            "trustworthy. Remove the TCP proxy."
        )
    return settings


def _is_public_page(value: str) -> bool:
    """An https address a person can open: a host, no sign-in data, no blanks."""
    if any(char.isspace() for char in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.hostname) and "@" not in value


def validate_settings(settings: McpSettings) -> None:
    if settings.access_token_ttl_seconds > 3600:
        raise McpConfigError("MCP_ACCESS_TOKEN_TTL_SECONDS must be at most 3600")
    header = settings.client_ip_header
    if header in FORWARDING_CHAINS or not re.fullmatch(r"[a-z0-9-]*", header):
        raise McpConfigError(
            "MCP_CLIENT_IP_HEADER must name a header holding one address that the "
            "proxy writes over the client's value (Railway: x-real-ip), or be empty"
        )
    if settings.widget_domain:
        parsed = urlparse(settings.widget_domain)
        if (
            parsed.scheme != "https"
            or not parsed.netloc
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise McpConfigError(
                "MCP_WIDGET_DOMAIN must be an https origin without path or query"
            )
    elif settings.environment in SUBMITTED_ENVIRONMENTS:
        # OpenAI: a plugin with UI is submitted only with a dedicated, unique
        # component origin (_meta.ui.domain). Production never runs without.
        raise McpConfigError(
            "MCP_WIDGET_DOMAIN is required in production: the calendar component "
            "needs a dedicated https origin (OpenAI's _meta.ui.domain)"
        )
    for name, value in (
        ("MCP_TERMS_URL", settings.terms_url),
        ("MCP_PRIVACY_URL", settings.privacy_url),
    ):
        if value and not _is_public_page(value):
            raise McpConfigError(f"{name} must be the https address of a page")
    if bool(settings.terms_url) != bool(settings.privacy_url):
        raise McpConfigError(
            "MCP_TERMS_URL and MCP_PRIVACY_URL belong together: set both or neither"
        )
    for name, value in (
        ("MCP_DATA_SECRET", settings.data_secret),
        ("MCP_ANALYTICS_SECRET", settings.analytics_secret),
    ):
        if len(value) < 32:
            raise McpConfigError(f"{name} must be at least 32 characters")
    secrets_in_use = [
        settings.data_secret,
        settings.analytics_secret,
        settings.login_csrf_secret,
        settings.grant_fingerprint_secret,
    ]
    present = [value for value in secrets_in_use if value]
    if len(set(present)) != len(present):
        raise McpConfigError(
            "MCP_DATA_SECRET, MCP_ANALYTICS_SECRET, MCP_LOGIN_CSRF_SECRET and "
            "MCP_GRANT_FINGERPRINT_SECRET must be independently generated "
            "(two of them are equal)"
        )
    if settings.auth_mode == "builtin":
        if not settings.private_key_pem:
            raise McpConfigError(
                "MCP_OAUTH_PRIVATE_KEY is required in builtin auth mode "
                "(generate with scripts/mcp/generate_keys.py)"
            )
        if len(settings.login_csrf_secret) < 32:
            raise McpConfigError("MCP_LOGIN_CSRF_SECRET must be at least 32 characters")
        if len(settings.grant_fingerprint_secret) < 32:
            raise McpConfigError(
                "MCP_GRANT_FINGERPRINT_SECRET must be at least 32 characters"
            )
        if settings.grant_fingerprint_secret == settings.login_csrf_secret:
            raise McpConfigError(
                "MCP_GRANT_FINGERPRINT_SECRET and MCP_LOGIN_CSRF_SECRET must be "
                "independently generated (they are equal)"
            )
        if not settings.terms_url and settings.environment in SUBMITTED_ENVIRONMENTS:
            # People create their account on this service's own page. The terms
            # say that creating one is agreeing to them, so the page has to show
            # them first, and the policy where the data is asked for (GDPR 13).
            raise McpConfigError(
                "MCP_TERMS_URL and MCP_PRIVACY_URL are required in production: "
                "nobody creates an account without seeing both"
            )
    else:
        if not settings.external_issuer or not settings.external_jwks_url:
            raise McpConfigError(
                "MCP_EXTERNAL_ISSUER and MCP_EXTERNAL_JWKS_URL are required "
                "in external auth mode"
            )
        if urlparse(settings.external_jwks_url).scheme != "https":
            raise McpConfigError("MCP_EXTERNAL_JWKS_URL must be https")
