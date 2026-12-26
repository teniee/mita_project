# Secrets and security findings (ChatGPT app audit)

Scope: current tree and full git history of `teniee/mita_project`
(1,371 commits, all refs) on 2026-10-02. Scanner: `gitleaks git --redact`
(174 raw findings), then manual triage. **No secret value is reproduced
here.** Fingerprints are the first 12 hex characters of SHA-256 of the
value, so the owner can match them against the current value without either
side disclosing it:

```bash
printf '%s' "$VALUE" | shasum -a 256 | cut -c1-12
```

The repository is **public** (`gh repo view` → `"visibility":"PUBLIC"`), so
anything in history must be treated as disclosed.

## Confirmed

| # | What | Where (first commit) | Fingerprint | Evidence it is still in use | Required action |
|---|---|---|---|---|---|
| S-1 | Supabase **secret key** (`sb_secret_…`) for project `atdcxppfflmiwjwjuqyl` | `.mcp.json` @ `f83ad16` (2025-12-16), still in `3f0bb68`; untracked in `95193a3` (DEF-003) | `825ad855969b` | The untracked local `.mcp.json` today holds a value with the **same fingerprint** → not rotated as of this audit | Rotate in Supabase (OWNER_ACTIONS O-1) |
| S-2 | Upstash Redis password (`integral-jaybird-23463.upstash.io`) | same file/commits | `9b824f818673` | Same fingerprint in the local `.mcp.json` today → not rotated | Rotate in Upstash; update every Railway variable that embeds it (O-2) |
| S-3 | OpenAI project key (`sk-proj…`, 164 chars) | `agent_finance_advisor.py` @ `2f2c1f11` (2025-06-11) | `86d0921d9661` | Not checked (validating it would mean using it) | Revoke in OpenAI dashboard if it still exists (O-3) |
| S-4 | `.env.production` committed with `JWT_SECRET` (`7d2122790a81`), `JWT_PREVIOUS_SECRET` (`4533279340f8`), `SECRET_KEY` (`9663211c9f9f`), `REDIS_PASSWORD` (`bca91625a628`), `REDIS_URL` (`cb2190673a19`), `DATABASE_URL` (`1b5a12cfe5c9`; its password = `POSTGRES_PASSWORD`, `4a844b1f918f`), `OPENAI_API_KEY` (`4c84d7d9e712`, placeholder-shaped) | `0881bf7e` (2025-09-06), also `.env.production.test` | as listed | Not checked by Claude — reading production variables is owner-only | Owner runs `scripts/mcp/check_leaked_secrets.py` (O-4); rotate any match. A matching `SECRET_KEY` or `JWT_PREVIOUS_SECRET` means anyone can make MITA access tokens for any user (corrected 2026-12-22: the API signs with `SECRET_KEY`, also accepts `JWT_PREVIOUS_SECRET`, and refuses a token signed with `JWT_SECRET`). |
| S-5 | **Closed: removed, verified by reading on 2026-11-17.** Production database `mita-production-db` (Railway Postgres 17) had a public TCP proxy `shinkansen.proxy.rlwy.net:12880` → 5432 | Railway config, seen 2026-10-11; not documented in the repo | — | Live | Remove unless needed (O-4b). The API's `DATABASE_URL` is recorded as the private host `mita-production-db.railway.internal` (docs/owner-dependencies-checklist.md); confirm before removing |

Full historical inventory (2026-10-11): every secret-like value in every
revision of `.env.production` / `.env.production.test` (`bf69fae`,
`7d3af83`, `0881bf7`), `.mcp.json` (`f83ad16`, `3f0bb68`) and
`agent_finance_advisor.py` (`2f2c1f1`) — 33 fingerprints. The two older
`.env.production` generations hold placeholders only; `APNS_KEY`
(`c2283908c30d`) is 24 characters and may be a file path. All 33 are embedded
in `scripts/mcp/check_leaked_secrets.py`, which compares live variables by
whole value, URL password and bearer token and prints names only
(`tests_mcp/test_leaked_secret_check.py` keeps this table and the script in
step).

**Completed on 2026-12-22.** The list of October was read from four files. This
time every version of every file in the history was read (8,551 of them), next
to a new run of `gitleaks` (1,520 commits; nothing new since October but false
alarms). Ten values that look real had been missed, so a "0 matches" of the
script before this date proves nothing. It knows 43 now:

| # | What | Fingerprint |
|---|---|---|
| S-6 | A signing secret | `e13b9a1df25a` |
| S-7 | A database password | `9ffb98231f25` |
| S-8 | A Redis password (Upstash) | `9607e86cfd7f` |
| S-9 | Two signing secrets | `451e1932ccc3`, `4508fc318e0f` |
| S-10 | A Grafana password | `5d0865030885` |
| – | Four values of settings files for development and staging, 2025 | `955c532c9a19`, `fac151a05a07`, `eeb66308fe6c`, `64cfc06f3701` |

None of them stands in the current files of `main`, the release branches or
`website`. Where each one stood is in the owner's own inventory, not here. What
to do: `../release/credential-rotation-checklist.md`.

Notes:

* `jwt` findings in `mobile_app/integration_test/inject_tokens_test.dart`,
  `mobile_app/test/**`, `tests/integration/test_auth_integration.py` are test
  fixtures; whether they were signed with a production secret depends on S-4.
* `gcp-api-key` findings are Firebase client keys in `firebase_options.dart`
  / `google-services.json`. They are public by design; they must be
  restricted by app/bundle id (`FIREBASE_API_KEY_RESTRICTIONS.md` already
  describes this; not verified in Google Cloud).
* History purge (BFG / `git filter-repo`) does not un-disclose a value in a
  public repo; rotation is the fix. Purging is optional hygiene.
* `.mcp.json.example` is a developer-tooling template (Flutter/Supabase/Redis
  MCP clients for the IDE). It is **not** the production ChatGPT MCP server
  and is unrelated to `app/mcp/`.

## Design-level findings relevant to the MCP service

* The MITA access token carries `write:transactions` / `write:budget` for
  every basic user. The MCP service never accepts a MITA token; its own
  tokens carry only `profile:read` / `finance:read`.
* `verify_token` fails **open** on Redis blacklist and DB token-version
  errors. The MCP verifier checks `users.token_version` on every tool call
  through the same read-only session and fails **closed**.

## What the MCP service adds to the secret inventory

| Variable | Purpose | Rotation impact |
|---|---|---|
| `MCP_OAUTH_PRIVATE_KEY` | RS256 signing key for MCP access tokens | Rotating invalidates outstanding access tokens (≤15 min); refresh tokens keep working |
| `MCP_OAUTH_PREVIOUS_PUBLIC_KEY` | optional, verify-only during rotation | |
| `MCP_LOGIN_CSRF_SECRET` | HMAC for the login form CSRF token | rotating invalidates open login pages only |
| `OPENAI_APPS_CHALLENGE_TOKEN` | domain verification token (not secret) | |

None of these are committed; `scripts/mcp/generate_keys.py` prints a key for
the owner to paste into Railway.
