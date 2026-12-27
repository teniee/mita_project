"""``/health`` names the build, and a client can check every field of it
(owner brief 2026-12-18, §2; 2026-12-19, §6: "verify deployed SHA, /health,
initialize.serverInfo, tools/list, resources/list, schema revision, widget URI
and HTML fingerprint").

What a client sees is what the fingerprint describes: the digest of the tool
list a CLIENT receives equals ``tools_sha256``, the component a client reads
equals ``component_sha256``, the instructions a client receives in
``initialize`` equal ``instructions_sha256`` — so ``scripts/mcp/
build_fingerprint.py`` and ``scripts/mcp/smoke_release_212.py`` recompute
them from a deployed service and compare, never trusting the label.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.mcp import MCP_SERVER_VERSION
from app.mcp.build_info import SCHEMA_REVISION, build_commit, sha256_text, tools_digest
from app.mcp.serializers import WIDGET_PAYLOAD_VERSION
from app.mcp.ui import CALENDAR_URI, calendar_html
from tests_mcp.conftest import http_client, mcp_client, mint_token, started

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"


def alembic_heads() -> set:
    """Revisions no other revision names as its parent, read from the files
    as text (nothing imported)."""
    revisions, parents = set(), set()
    for path in VERSIONS.glob("*.py"):
        text = path.read_text()
        found = re.search(r'^revision\s*(?::\s*str\s*)?=\s*["\']([^"\']+)', text, re.M)
        if not found:
            continue
        revisions.add(found.group(1))
        down = re.search(r"^down_revision[^=]*=\s*(.+)$", text, re.M)
        if down:
            parents.update(re.findall(r'["\']([^"\']+)["\']', down.group(1)))
    return revisions - parents


def test_the_schema_revision_is_the_repositorys_head():
    assert alembic_heads() == {SCHEMA_REVISION}


def test_only_a_full_commit_sha_is_reported():
    sha = "38a3e6f5bb389571d14b976db8a054ba395c81c6"
    assert build_commit({"RAILWAY_GIT_COMMIT_SHA": sha}) == sha
    assert build_commit({"MITA_BUILD_COMMIT": sha.upper()}) == sha
    assert (
        build_commit({"RAILWAY_GIT_COMMIT_SHA": sha, "MITA_BUILD_COMMIT": "f" * 40})
        == sha
    )
    for value in ("38a3e6f", "", "z" * 40, sha + "0", "main"):
        assert build_commit({"RAILWAY_GIT_COMMIT_SHA": value}) is None


async def test_what_a_client_receives_is_what_health_names(make_service, seed):
    user = await seed.user()
    service = make_service()
    async with started(service):
        async with mcp_client(service, mint_token(service, user)) as client:
            tools = (await client.list_tools()).tools
            resources = {str(r.uri) for r in (await client.list_resources()).resources}
            component = (await client.read_resource(CALENDAR_URI)).contents[0].text
            instructions = client.instructions
            server_info = client.server_info
    service = make_service()
    async with started(service):
        async with http_client(service, None) as http:
            health = (await http.get("/health")).json()

    build = health["build"]
    assert health["status"] == "ok" and health["version"] == MCP_SERVER_VERSION
    assert build["version"] == MCP_SERVER_VERSION
    assert build["schema_revision"] == SCHEMA_REVISION
    assert build["payload_version"] == WIDGET_PAYLOAD_VERSION
    # the tool list as a CLIENT received it hashes to the published digest
    assert build["tools_count"] == len(tools)
    assert build["tools_sha256"] == tools_digest(tools)
    # the component a client reads is the one named, and this checkout's
    assert build["component_uri"] == CALENDAR_URI and CALENDAR_URI in resources
    assert build["component_sha256"] == sha256_text(component)
    assert build["component_sha256"] == sha256_text(calendar_html())
    # the instructions a client receives in initialize
    assert build["instructions_sha256"] == sha256_text(instructions or "")
    assert server_info.version == MCP_SERVER_VERSION
    # a test service has no commit to report (no platform variable)
    assert build["commit"] is None
    calendar = next(t for t in tools if t.name == "show_financial_calendar")
    assert (calendar.meta or {})["ui"]["resourceUri"] == build["component_uri"]


async def test_public_server_matches_submission_without_synthetic_tools(make_service):
    from app.mcp.tools import PUBLISHED_TOOLS, RELEASE_TOOLS
    from tests_mcp.conftest import make_settings

    assert set(PUBLISHED_TOOLS) - set(RELEASE_TOOLS) == {
        "get_money_history",
        "set_money_on_hand",
        "record_income",
        "correct_income",
        "cancel_balance_check",
    }
    assert len(RELEASE_TOOLS) == 30
    for env in ("prod", "production", "staging"):
        service = make_service(make_settings(environment=env))
        names = {tool.name for tool in await service.server.list_tools()}
        assert names == set(PUBLISHED_TOOLS if env == "staging" else RELEASE_TOOLS)
