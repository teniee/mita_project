#!/usr/bin/env python3
"""Is the deployed MCP service THIS checkout? Compare its ``/health`` build
with the one this checkout would publish, without signing in.

    python scripts/mcp/build_fingerprint.py                     # this checkout
    python scripts/mcp/build_fingerprint.py --base-url https://<host> \\
        [--expect-commit <40-hex sha>]                           # compare

Owner brief 2026-12-18 (§2) and 2026-12-19 (§6): a connection's name proves
nothing — the build does. The local fingerprint is computed by the same code
the server runs (``app/mcp/build_info.py``) on a service built in process
with throwaway settings for the target environment. Production omits the
five synthetic cash pilot tools. Nothing connects to a database. ``commit`` is compared with
``--expect-commit`` (default: ``git rev-parse HEAD``), ``environment`` is
only printed. Prints field names and digests only; exit 1 on any mismatch.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import httpx2

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

COMPARED = (
    "version",
    "schema_revision",
    "component_uri",
    "component_sha256",
    "payload_version",
    "tools_count",
    "tools_sha256",
    "instructions_sha256",
)


async def local_build(environment: str = "test") -> Dict[str, Any]:
    from app.mcp.auth.keys import generate_private_key_pem
    from app.mcp.build_info import build_info
    from app.mcp.config import McpSettings
    from app.mcp.serializers import WIDGET_PAYLOAD_VERSION
    from app.mcp.server import INSTRUCTIONS, build_service

    secret = "x" * 48
    settings = McpSettings(
        environment=environment,
        public_url="https://fingerprint.invalid",
        auth_mode="builtin",
        private_key_pem=generate_private_key_pem(2048),
        login_csrf_secret=secret,
        grant_fingerprint_secret=secret,
        data_secret=secret,
        analytics_secret=secret,
    )
    service = build_service(settings)
    return build_info(
        environment=settings.environment,
        tools=await service.server.list_tools(),
        instructions=INSTRUCTIONS,
        payload_version=WIDGET_PAYLOAD_VERSION,
    )


def head_commit() -> Optional[str]:
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base-url")
    parser.add_argument("--expect-commit")
    args = parser.parse_args()

    if not args.base_url:
        local = asyncio.run(local_build())
        local["commit"] = head_commit()
        print(json.dumps(local, indent=2, sort_keys=True))
        return 0

    response = httpx2.get(args.base_url.rstrip("/") + "/health", timeout=30)
    body = response.json()
    remote = body.get("build") or {}
    local = asyncio.run(local_build(remote.get("environment", "test")))
    print(f"/health HTTP {response.status_code} status={body.get('status')}")
    failures = 0
    for field in COMPARED:
        same = remote.get(field) == local.get(field)
        failures += 0 if same else 1
        shown = remote.get(field)
        print(f"{'SAME' if same else 'DIFF'}  {field}: {shown}")
        if not same:
            print(f"      this checkout: {local.get(field)}")
    expected = (args.expect_commit or head_commit() or "").lower()
    same = bool(expected) and remote.get("commit") == expected
    failures += 0 if same else 1
    print(f"{'SAME' if same else 'DIFF'}  commit: {remote.get('commit')}")
    if not same:
        print(f"      expected: {expected or '(unknown)'}")
    print(f"      environment: {remote.get('environment')}")
    if response.status_code != 200 or body.get("status") != "ok":
        failures += 1
    print("fingerprint: " + ("MATCH" if failures == 0 else f"{failures} MISMATCH"))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
