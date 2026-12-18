"""What exactly is running: a fingerprint of the build, safe to publish.

The owner's brief of 2026-12-18 (§2): the name a connection has on a device
("MITA Finance Staging 2.12") proves nothing. ``/health`` therefore names the
build — the version, the commit Railway built (``RAILWAY_GIT_COMMIT_SHA``,
or ``MITA_BUILD_COMMIT`` for a local or CI image), the environment, the
calendar component's URI and the SHA-256 of the HTML it serves, the month
payload version, the schema revision the code needs, and a SHA-256 over the
published tool list (names, descriptions, schemas, annotations, ``_meta``)
and over the server instructions — so a client, the CI job and
``scripts/mcp/build_fingerprint.py`` can tell a stale deployment, a stale
template or a different tool contract apart without signing in.

Nothing here is a secret or user data: no host name beyond what the request
already used, no variable values other than the commit, no counts of rows.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Iterable, Optional

from app.mcp import MCP_SERVER_VERSION
from app.mcp.ui import CALENDAR_URI, calendar_html

# The newest alembic revision the service needs (tested equal to the
# repository's head, ``tests_mcp/test_build_info.py``).
SCHEMA_REVISION = "0047"

COMMIT_VARIABLES = ("RAILWAY_GIT_COMMIT_SHA", "MITA_BUILD_COMMIT")


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def build_commit(environ: Optional[Dict[str, str]] = None) -> Optional[str]:
    """The commit the image was built from, when the platform says so: a
    40-hex SHA only (anything else is not reported)."""
    env = os.environ if environ is None else environ
    for name in COMMIT_VARIABLES:
        value = (env.get(name) or "").strip().lower()
        if len(value) == 40 and all(c in "0123456789abcdef" for c in value):
            return value
    return None


def canonical_tools(tools: Iterable[Any]) -> list:
    """The published tool list as plain data, sorted by name: what a client
    reads in ``tools/list``."""
    found = []
    for tool in tools:
        data = tool.model_dump(mode="json", by_alias=True, exclude_none=True)
        found.append(data)
    return sorted(found, key=lambda item: item.get("name", ""))


def tools_digest(tools: Iterable[Any]) -> str:
    payload = json.dumps(canonical_tools(tools), sort_keys=True, separators=(",", ":"))
    return sha256_text(payload)


def build_info(
    *,
    environment: str,
    tools: Iterable[Any],
    instructions: str,
    payload_version: int,
    environ: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    tools = list(tools)
    return {
        "version": MCP_SERVER_VERSION,
        "commit": build_commit(environ),
        "environment": environment,
        "schema_revision": SCHEMA_REVISION,
        "component_uri": CALENDAR_URI,
        "component_sha256": sha256_text(calendar_html()),
        "payload_version": payload_version,
        "tools_count": len(tools),
        "tools_sha256": tools_digest(tools),
        "instructions_sha256": sha256_text(instructions or ""),
    }


__all__ = [
    "SCHEMA_REVISION",
    "build_commit",
    "build_info",
    "canonical_tools",
    "sha256_text",
    "tools_digest",
]
