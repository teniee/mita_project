# MITA MCP — staging (observed 2026-10-03, v2 update 2026-10-13, credentials rotated 2026-10-23, MCP 2.4.0 since 2026-10-28, `0af8435` deployed 2026-11-02, MCP 2.5.0 `fad9110` since 2026-11-02 22:39 UTC, MCP 2.6.0 `c5a317c` since 2026-11-03 17:58 UTC; MCP 2.7.0 `2ab2e0f` since 2026-11-04 07:27 UTC; MCP 2.8.0 `601a3d7` since 2026-11-04 23:19 UTC, alembic 0044; MCP 2.8.0 `601a3d7` since 2026-11-04 23:19 UTC; MCP 2.9.0 `789bfb6` since 2026-11-09 18:13 UTC; MCP 2.10.0 `8970756` since 2026-11-12 18:28 UTC; MCP 2.11.0 `65adcd9` since 2026-11-16 17:22 UTC; MCP 2.11.0 with Gate 1 `edb306f` since 2026-11-24 17:57 UTC, alembic 0045; MCP 2.11.0 with the G2-D1 fix `7893eca` since 2026-11-29 17:58 UTC; MCP 2.11.0 with MB-1 / ME-2 / ME-3 `ae95f9c` since 2026-11-30 18:46 UTC; the final sprint `38a3e6f` with alembic 0046 since 2026-12-10 16:21 UTC; MCP 2.12.0 `e17c252d` with alembic 0047 since 2026-12-21 19:33 UTC; MCP 2.13.0 `374da23a` since 2026-12-22 07:07 UTC; MCP 2.13.1 `3ba8ffe3` since 2026-12-22 11:10 UTC; the release candidate `21a5a7eb`, also 2.13.1, since 2026-12-23 08:03 UTC; MCP 2.13.2 `8e9b00cf` since 2026-12-24 06:36 UTC)

## What exists

| Item | Value | Status |
|---|---|---|
| Railway project | `mita-mcp-staging` (`497476f2-de93-44b7-b170-2b175c8d5621`) — **separate project**, no access to the production project's variables, services or database | STAGING VERIFIED |
| Environment | `staging` (`0f67cf7a-5ce4-472e-a842-2e5448d64c08`) | STAGING VERIFIED |
| MCP service | `mita-mcp-staging` (`833466fc-f7f2-4d51-8db1-48edfbb46057`), Dockerfile `deploy/mcp/Dockerfile`, healthcheck `/health`, restart ON_FAILURE ×5, **1 replica** (region `asia-southeast1-eqsg3a`), source `teniee/mita_project` @ `feat/launch-readiness` **pinned to commit `8e9b00cf`** (MCP 2.13.2) since 2026-12-24 06:36 UTC, deployment `9b7ef541-aca3-4c8e-b772-feb3faa421d7` (before: `21a5a7eb` / `82558f64` 2.13.1, the release candidate until then, from 2026-12-23 08:03 UTC, `3ba8ffe3` / `2daaf446` 2.13.1 from 2026-12-22 11:10 UTC, which Railway itself moved to another machine as `d2cd4ff4` on 2026-12-22 21:42 UTC, `374da23a` / `531b7c3b` 2.13.0 from 2026-12-22 07:07 UTC, `e17c252d` / `d1d279fe` 2.12.0 with migration 0047 from 2026-12-21 19:33 UTC, `38a3e6f` / `f3af946d` 2.11.0, the final sprint with migration 0046, from 2026-12-10 16:21 UTC, `ae95f9c` / `f579a497` 2.11.0 with MB-1 / ME-2 / ME-3 from 2026-11-30 18:46 UTC, `7893eca` / `7007919d` 2.11.0 with the G2-D1 fix from 2026-11-29 17:58 UTC, `edb306f` / `4e22b865` 2.11.0 with Gate 1 and migration 0045 from 2026-11-24 17:57 UTC, `65adcd9` / `da577082` 2.11.0 from 2026-11-16 17:22 UTC, `8970756` / `b1b09ac9` 2.10.0 from 2026-11-12 18:28 UTC, `789bfb6` / `20c1191f` 2.9.0 from 2026-11-09 18:13 UTC, `601a3d7` / `618cd6d9` 2.8.0 from 2026-11-04 23:19 UTC, `2ab2e0f` / `390805cb` 2.7.0 from 2026-11-04 07:27 UTC, `c5a317c` / `62d3a0d1` 2.6.0 from 2026-11-03 17:58 UTC). Deploy another commit by connecting the source again with it — not "Redeploy", which rebuilds the current one (before: `f59401b` / `148b5467` 2.6.0 from 2026-11-03 17:33 UTC, `fad9110` / `ef108adc` 2.5.0 from 2026-11-02 22:39 UTC, `0af8435` / `ef207e6e` 2.4.0 with V7 from 2026-11-02 18:42 UTC, `73ff153` / `56524faf` 2.4.0 from 2026-10-28 19:10 UTC, `2817bb6` / `724189ec` 2.3.0 from 2026-10-28 02:08 UTC, `dbdc118` / `7fd7783b` 2.2.0 — the financial calendar and the v4 sign-in page — from 2026-10-24 20:10 UTC, `de96251` / `b4f6d2fd` from 2026-10-23 20:13 UTC — the v3 sign-in page, not approved, and `opentelemetry-api` 1.45.1 —, `1e24bf4` / `dd8b4894` from 2026-10-23 18:02 UTC, `ee388c0` / `33783139` from 2026-10-23 12:12 UTC, `79efb1d` / `87d26668` 2.1.0 from 2026-10-18 — the re-pin of 2026-10-21 waited for Railway's build pause —, `461abcf` / `174528cf` 2.0.0 from 2026-10-13, `fcd7ae3` from 2026-10-11, `842d365` on which the v1 real-ChatGPT acceptance ran). Pushes do not redeploy it | STAGING VERIFIED |
| Database | Railway Postgres 18 template (18.7 since 2026-12-13, updated by Railway itself; 18.6 before), private network only, alembic `0047` since 2026-12-21 (2.12.0 below; before: `0046` since 2026-12-10 16:20 UTC, one column on `mcp_user_profiles`; `0045` since 2026-11-24 17:56 UTC, two columns on `scheduled_expenses`, Gate 2 below; `0044` — 2.9.0 added no migration, only 1,838 regional observations on 2026-11-09; since 2026-11-04 23:0x UTC: `mcp_setup_answers`, `regional_observations`, `regional_ingestion_runs`; `0042` since 2026-11-04 07:2x; `0040` since 2026-10-28). The MCP service connects as the least-privilege role `mita_mcp` (`scripts/mcp/mcp_service_role.sql`) on `postgres.railway.internal`; the read-only `mita_analytics_reader` exists (password not kept — reset before use). Both stored passwords were rotated on 2026-10-23 (see "Credential rotation"). Temporary TCP proxies used for migrations and checks (2026-10-03, 2026-10-13, 2026-10-18, three times on 2026-10-23, twice on 2026-10-28, once on 2026-11-02) were removed and verified no longer serving Postgres; none was opened on 2026-10-24 (no migration; see "Left on staging") | STAGING VERIFIED |
| Public URL | `https://mita-mcp-staging-staging.up.railway.app` (Railway-managed TLS) | STAGING VERIFIED |
| Custom domain | none (not needed for staging) | — |

Why one replica: OAuth/tool/login rate limits are in-memory per replica
(`app/mcp/ratelimit.py`). Do not scale `mita-mcp-staging` above 1 until they
move to Redis.

Why pinned: staging must run exactly the reviewed code. To deploy a newer
commit: Railway → mita-mcp-staging → Settings → Source → set the commit, or
`connect-service-source` with `commitSha`.

Note: Railway now reports config-as-code (`railway.json`) as **deprecated**;
the service settings above were set directly on the service.
`deploy/mcp/railway.json` remains only as a record of the intended values.

## Environment variables (complete set read by the code)

From `app/mcp/config.py`, `app/mcp/__main__.py` and `app/core/config.py`.

| Variable | Required | Purpose | How to generate | Secret? |
|---|---|---|---|---|
| `ENVIRONMENT` | yes | `staging` or `production`; both are strict (HTTPS-only public URL, no localhost/test Host allowances) | literal | no |
| `MCP_PUBLIC_URL` | yes | public origin (no path); resource = `<origin>/mcp`, issuer = origin | the Railway or custom domain | no |
| `DATABASE_URL` | yes | this environment's PostgreSQL | Railway reference `${{Postgres.DATABASE_URL}}` | yes |
| `MCP_OAUTH_PRIVATE_KEY` | yes (builtin auth) | RS256 signing key for access tokens; `kid` = RFC 7638 thumbprint, derived automatically | `scripts/mcp/generate_keys.py` | yes |
| `MCP_OAUTH_PREVIOUS_PUBLIC_KEY` | no | verify-only key during rotation | public half of the old key | no |
| `MCP_LOGIN_CSRF_SECRET` | yes | consent-page CSRF + pending-request HMAC only | `generate_keys.py` | yes |
| `MCP_GRANT_FINGERPRINT_SECRET` | yes | HMAC binding grants to the password hash; must differ from the CSRF secret; rotating it revokes all ChatGPT grants | `generate_keys.py` | yes |
| `MCP_DATA_SECRET` | yes | keys for opaque transaction references, signed budget drafts and list cursors (HKDF per purpose); rotating it only invalidates outstanding ones | `generate_keys.py` | yes |
| `MCP_ANALYTICS_SECRET` | yes | HMAC key for pseudonymous analytics ids; must stay stable (rotation splits every user's history) | `generate_keys.py` | yes |
| `JWT_SECRET`, `SECRET_KEY` | production: yes; staging: recommended | required by `app.core.config` at import in production; unused by MCP; never the API's values | `generate_keys.py` | yes |
| `MCP_METRICS_TOKEN` | no | enables `/metrics` (bearer) | `generate_keys.py` | yes |
| `MCP_AUTH_MODE` | no (`builtin`) | `builtin` or `external` | literal | no |
| `MCP_EXTERNAL_ISSUER`, `MCP_EXTERNAL_JWKS_URL`, `MCP_EXTERNAL_USER_CLAIM` | external mode only | external IdP | from the IdP | no |
| `MCP_OAUTH_ALLOWED_REDIRECT_PREFIXES` | no | redirect policy (default: ChatGPT's two forms) | literal | no |
| `MCP_ACCESS_TOKEN_TTL_SECONDS` / `MCP_REFRESH_TOKEN_TTL_SECONDS` | no (900 / 2592000) | token lifetimes | literal | no |
| `MCP_TOOL_CALLS_PER_MINUTE` / `MCP_LOGIN_ATTEMPTS_PER_MINUTE` / `MCP_OAUTH_REQUESTS_PER_MINUTE` / `MCP_REGISTRATIONS_PER_HOUR` | no (60 / 10 / 30 / 5) | per-replica rate limits (sign-ups per IP per hour) | literal | no |
| `MCP_CLIENT_IP_HEADER` | no (`x-real-ip`) | the header Railway's HTTP edge writes the client's address into, over anything the client sent; per-IP limits count by it (`X-Forwarded-For` never: its last hop is a rotating edge address). Empty = count by TCP connection. The service refuses to start with it while it has a TCP proxy (`RAILWAY_TCP_PROXY_PORT`) | literal | no |
| `MCP_SUPPORT_URL` | no | link on the consent page | literal | no |
| `MCP_WIDGET_DOMAIN` | production: yes (startup refuses without it, since 2026-10-27); staging: set it for the real-ChatGPT acceptance | https origin (no path; a trailing `/` is dropped) for the calendar component's `_meta.ui.domain`; unset = the host's shared sandbox origin | the service's own origin (staging: `https://mita-mcp-staging-staging.up.railway.app`) | no |
| `OPENAI_APPS_CHALLENGE_TOKEN` | for OpenAI domain verification only | body of `/.well-known/openai-apps-challenge` | OpenAI dashboard | no |
| `PORT` | no (8080) | listen port (domain targets 8080) | literal | no |
| `LOG_LEVEL` | no | logging | literal | no |

Set on staging (names only): `DATABASE_URL` (role `mita_mcp`), `ENVIRONMENT, JWT_SECRET, LOG_LEVEL,
MCP_ANALYTICS_SECRET, MCP_AUTH_MODE, MCP_DATA_SECRET, MCP_GRANT_FINGERPRINT_SECRET,
MCP_LOGIN_ATTEMPTS_PER_MINUTE, MCP_LOGIN_CSRF_SECRET, MCP_METRICS_TOKEN,
MCP_OAUTH_PRIVATE_KEY, MCP_OAUTH_REQUESTS_PER_MINUTE, MCP_PUBLIC_URL,
MCP_TOOL_CALLS_PER_MINUTE, MCP_TRUSTED_PROXY_HOPS, MCP_WIDGET_DOMAIN, PORT, SECRET_KEY`
(`MCP_TRUSTED_PROXY_HOPS` is not read since `0af8435`; left in place because
deleting a variable redeploys the service). All
secrets were generated fresh for staging with `generate_keys.py --out` and
pushed with the Railway CLI (`--stdin`; the two v2 secrets on 2026-10-13);
the local copies were deleted. No production value was used. All of them
were rotated on 2026-10-23 after Railway's security incident (below).

## MCP 2.3.0 — deployed 2026-10-28 (`2817bb6`, deployment `724189ec`)

`MCP_WIDGET_DOMAIN=https://mita-mcp-staging-staging.up.railway.app` set with
`--skip-deploys` before the re-pin; no migration (head `0039`).

## MCP 2.4.0 — deployed 2026-10-28 (`73ff153`, deployment `56524faf`)

F-11 (`user-budget-lines.md`). CI run 40743607667 green on `73ff153`. Through
a temporary TCP proxy: `alembic upgrade head` `0039 → 0040` (only
`mcp_budget_lines`, 0 rows), then `GRANT SELECT, INSERT, UPDATE, DELETE ON
mcp_budget_lines TO mita_mcp` (checked with `has_table_privilege`; no
TRUNCATE/REFERENCES); proxies removed and verified. `/health` 2.4.0.
`e2e_http.py` 31 + 24 PASS (restart between), `e2e_v2.py` 85/85 incl. the
F-11 steps, F-11 smoke 19/19, isolation 11/11, logs clean. One check failed:
`staging_failure_modes.py` 23/24 — `/authorize` answered a 40-request burst
with 40 × 400, never 429 (V7, next section). Rollback: re-pin `2817bb6` (it
ignores the table; `0040` can stay).

## V7 per-IP limits — deployed 2026-11-02 (`0af8435`, deployment `ef207e6e`)

Cause (`oauth-security-audit.md`, V7): the per-IP limits counted the last
`X-Forwarded-For` hop, which on Railway is a rotating edge address; they now
count the `X-Real-IP` Railway's edge writes (the TCP peer without it), and
uvicorn no longer takes the client from `X-Forwarded-For`. No migration, no
variable change (`MCP_CLIENT_IP_HEADER` unset = `x-real-ip`). CI run
41499645931 green on `0af8435`. The service has no TCP proxy (it refuses to
start with one).

Verified on staging (status codes and counts only):

| Check | Result |
|---|---|
| `/authorize`, 40 requests in a fresh minute | 30 × 400 (normal OAuth validation, no parameters), then 10 × 429 with `Retry-After: 60` |
| forged `X-Real-IP` / `X-Forwarded-For` / `Forwarded`; a new connection per request | 429 every time (same bucket) |
| 15 HTTP/1.1 + 16 HTTP/2 requests in a fresh minute | 30 × 400, then 429 (one bucket) |
| sign-up limit (5 per hour) | 1 account created, 4 refused as taken, then 429 — also with a forged `X-Real-IP` |
| sign-in limit (10 per minute) | 10 × 400, then 429 — also forged |
| lockout | 5 wrong passwords → the right one refused with the generic message, no code; a forged address does not unlock it; database: 5 failures, locked |
| slash redirect behind Railway's TLS | `/authorize/` → 307 to `https://…/authorize` |
| `e2e_http.py` | 31/31, restart, 24/24 (refresh survives, password change revokes both tokens, logs clean) |
| `staging_failure_modes.py` | 25/25 (incl. the 429 and the forged-header check) |
| `e2e_v2.py` / F-11 smoke | 85/85 / 19/19 — F-11 unchanged |
| logs | 441 application lines: no e-mail, token, code, password, amount, client address or budget-line label (the only address is uvicorn's bind `0.0.0.0`); Railway's HTTP log: no query strings |

Every account the checks created was deleted (5 users, as before); the
temporary proxy was removed and Postgres no longer answers there. Rollback:
re-pin `73ff153` (per-IP limits then break again, nothing else changes).

## MCP 2.13.2 — deployed 2026-12-24 06:36 UTC (`8e9b00cf`, deployment `9b7ef541`, no migration)

Deployed with the owner's word of 2026-12-24, for staging only, after CI was
green on that exact commit (run 51457214624). What it corrects:
`release-2.13.2/README.md`. Every check was run from outside over public HTTPS,
with fictional accounts made for it. The calendar was drawn in Chromium and
WebKit on a computer, by MITA's own review page. **That is not ChatGPT and not
an iPhone.**

| Step | Result |
|---|---|
| Before | The branch, draft PR #294 and the green run all name `8e9b00cf`. Staging: `build_fingerprint.py` MATCH for `21a5a7eb`; no staged change, no TCP proxy, one replica |
| Access | One temporary SSH key for this operation, `mita-staging-8e9b00cf`, registered at 06:30 UTC. No key was registered before. The way in was SSH through the Postgres container, never a TCP proxy |
| Database | alembic 0047 before and after, no migration, so no dump was made. A digest of every row of the 23 accounts, and the rights of `mita_mcp`: the same as on the day before, but for one account somebody had used since |
| Both builds, the same questions | Read only: the old and the new code each answered 12 questions for every account, just before the deployment and again at the end. Every answer had the same outcome. In the 13 accounts with a budget for December no line's amount differs. Ten have the same amount left to spend. Three have less, and the difference is to the cent what MITA now says is missing: two older made-up accounts whose budgets ask for more than their income, and one made for this check |
| Accounts on the old build | Three fictional people signed up through the page and planned December on 2.13.1 (100 checks), and a separate OAuth connection (34 checks). One of them has the errors: a $5 coffee every working day that the budget never mentions, and "Fuel" twice. Another one's income falls to $3,000 under a budget of $3,600: $1,950.00 "left", on track |
| Deployment | The service's source was connected to `8e9b00cfa3c8506f9cc0365a8fd5a5fa79dcaece` at 06:36:22 UTC; the new build answered at 06:36:49. Deployment `9b7ef541-aca3-4c8e-b772-feb3faa421d7`, SUCCESS |
| Build | `build_fingerprint.py --expect-commit 8e9b00cf…`: MATCH. 2.13.2, schema 0047, payload 3. The component v9 (`3b2317f0…`), the 30 tools (`4da59a45…`) and the instructions (`929aeebc…`) are all new: **ChatGPT needs a Refresh** |
| Across the deployment | All 27 accounts the same, row by row; the connection made before goes on, and a changed password ends it (24 checks) |
| The corrected sums | An ordinary account goes on unchanged (68). The coffee is $115.00 of December and Fuel is budgeted once, after a new preview (48). The income that falls (97): $1,350.00 left and "$600.00 is missing", not on track; with a rent of $1,450, $1,150.00 and $800.00; no income, −$1,650.00 and $3,600.00. Saved rows, payments, savings and limits stay |
| Release smoke | `smoke_release_212.py`: **262/262** |
| Calendar | `calendar_widget_review.py --axe`: **90/90**, and 39 more checks of a month with a shortfall, drawn at 320, 390 and 1280 px |
| Every tool, two people, reconnect | `e2e_v2.py`: **86/86** |
| Refusals | `staging_failure_modes.py`: **25/25** |
| Requests by mail | A copy of one's data (239 rows from 15 tables, nobody else's), a new password (26/26), three accounts deleted with nothing left in 51 tables, and refused at once (18/18). A new account on a deleted one's address: 57/57 |
| Logs | 06:36 to 06:54 UTC, 1,125 records: no error, no 5xx answer, no address, token or amount. Five warnings, all caused by the hostile requests. 434 tool calls, the median 0.18 s; a list of 23 expenses in one message took 15.9 s, as known. The copy was deleted |
| The 23 accounts afterwards | The same rows as before, by digest. The rights of `mita_mcp` too |
| Access removed | 06:55 UTC: the key was removed from Railway by its fingerprint, from the agent and from this Mac, and the tunnel was stopped. The list of keys is empty, as it was before |

**Left behind:** 14 registrations of the ChatGPT client that belong to nobody.
They hold nothing about a real person. One made-up account of the last check had
stayed too. The owner allowed its deletion the same day, this one account only,
with one temporary key:

| Step | Result |
|---|---|
| Before | 11:14 UTC: the same deployment and commit; no key registered, no TCP proxy, nothing staged. 24 accounts, exactly one with that address, 335 rows |
| Deletion | 11:15:56 to 11:17:13 UTC, with this release's own `delete_account.py`, through SSH through the Postgres container |
| Afterwards | 23 accounts, and in 51 tables no row names the deleted one. Compared row by row: exactly its 335 rows are gone, no other row went or changed. Four rows came: usage statistics of another account that was reading MITA at that moment |
| Access removed | 11:17:54 UTC. The list of keys is empty, a sign-in with the removed key is refused, the tunnel and all files are gone |
| The service | 11:18 UTC: `9b7ef541`, `build_fingerprint.py --expect-commit 8e9b00cf…`: MATCH |

Seen on the way, on 2026-12-24:

* **PostgreSQL is 18.7.** Railway installed the security update itself on
  2026-12-13 at 09:06 UTC, in its weekend window, and made a copy of the volume
  just before, kept for 30 days. There is no other backup and no schedule: Hobby
  offers none. For the production of its own MITA makes a daily copy itself
  (`../release/backups.md`); staging, with made-up people, has none.
* **Railway asks the live version for `/health` every 30 seconds**, since the
  deployment of 2026-12-21. Nobody switched that on
  (`../release/health-and-readiness.md`).

To go back: connect the source again with
`21a5a7ebd983dc322da27ad152beeab686179464` (branch `feat/launch-readiness`). The
schema is the same, 0047: never a database downgrade.

## The release candidate `21a5a7eb` (MCP 2.13.1) — deployed 2026-12-23 08:03 UTC (deployment `82558f64`, no migration)

Deployed after CI was green on that exact commit (run 51243957727). For the
ChatGPT service one thing is new since the day before: what MITA answers about
a category (#294). The updated libraries (#290) and the privacy fixes (#292)
belong to the app's own server. **Staging has no such server**: they were
proven by CI and by the rehearsal, not here. The ChatGPT service's own
libraries (`requirements-mcp.lock`) are the same as before.

Every check was run from outside over public HTTPS, with fictional accounts
made for it. The calendar was drawn in Chromium and WebKit on a computer, by
MITA's own review page. That is not ChatGPT and not an iPhone.

| Step | Result |
|---|---|
| Before | 07:50 to 07:56 UTC: still `3ba8ffe3`, `build_fingerprint.py`: MATCH; no staged change, no TCP proxy, one replica. The deployment was a new one, `d2cd4ff4` of 2026-12-22 21:42 UTC: Railway had moved the service by itself (reason "migrate"), with the same image and the same settings |
| Access | The owner allowed one temporary SSH key for this operation only: `mita-staging-21a5a7eb`, registered at 07:58 UTC. No key was registered before. The way in was SSH through the Postgres container, never a TCP proxy |
| Database | alembic 0047, 23 accounts, a digest of every account's rows (6,711 rows in 41 tables), the rights of `mita_mcp` (the same as the day before). Written were only the test accounts. No migration was run |
| Accounts on the old build | 08:00 to 08:02 UTC, still on `3ba8ffe3`: two fictional US accounts signed up through the page (69 checks), and a separate OAuth connection (34 checks). One of the two has its own budget lines for groceries and cigarettes, and showed the defect: asked for groceries, the history and the list said 4.00, "down 93.4 %", while the budget and the calendar said 70.00 |
| Deployment | The service's source was connected to `21a5a7ebd983dc322da27ad152beeab686179464`; the deployment was created at 08:02:45 UTC, and `/health` answered with the new build at 08:03:16. Deployment `82558f64-361f-4fe9-801b-b61803708bf1`, SUCCESS. No migration |
| Build | `build_fingerprint.py --expect-commit 21a5a7eb…`: MATCH on all nine fields (2.13.1, schema 0047, payload 3; the component v9 `b314ad7a…` and the 30 tools `a7c544c8…` are those of the build before) |
| Across the deployment | Digests just before and just after: all 26 accounts the same, row by row |
| The ordinary account made before | **72/72.** Every field of 13 reads is the same, the old connection goes on, no setup questions again, the calendar opens at its present address and at three earlier ones, a request sent twice records one expense; an expense added, corrected and deleted leaves everything as it was |
| The correction about categories | **82/82.** Asked for groceries, the history, the list, the breakdown, the summary, the budget and the calendar all say 70.00. After a correction, a move to the user's own line, a deletion and a new expense they say 60.00, 60.00, 56.00 and 70.00, everywhere. Groceries is named once in every overview (it was there twice), and "cigarettes" is found (it was 0.00). Every other read is the same as before |
| The OAuth connection made before | **24/24**: it survives the restart, and a changed password ends it |
| Release smoke | `smoke_release_212.py`: **215/215** |
| Calendar | `calendar_widget_review.py --axe`: **90/90**. Chromium and WebKit, 320 to 1280 px, light and dark |
| Every tool, two people, reconnect | `e2e_v2.py`: **86/86** |
| Refusals | `staging_failure_modes.py`: **25/25**, the per-IP limits included |
| Requests by mail | The release's own scripts. A copy of one's data: right (238 rows from 15 tables, nobody else's, no secret). A new password: the old connection and the old password are refused, the new one opens the same account (**26/26**). Deletion: first only shown, then done; its connection is refused at once, for reading and for writing, and its password signs nobody in (**6/6** for each of two accounts) |
| A new account on the deleted one's address | **57/57**: nothing of the old account, the setup from its beginning, no bill and no expense nobody said, a preview saves nothing, the next month is the same; one payment and one expense named are one of each |
| Logs | 08:03 to 08:14 UTC, 939 records: 934 info and 5 warnings that the checks cause on purpose (3 refused registrations, 2 replayed refresh tokens). No error, no 5xx answer, no address, token or amount. The copy was deleted |
| Clean-up | All nine accounts made for the checks were deleted, three of them with `delete_account.py`; 51 tables were searched for their ids, keys and addresses: nothing left. The other 23 accounts have the same rows as before by digest. What remains is tied to no account: 59 rows of usage statistics and 9 registrations of the ChatGPT client |
| Access removed | 08:14 UTC: the key was removed from Railway by its fingerprint, from the agent and from this Mac, and the tunnel was stopped. The list of keys is empty, as it was before; looked at again at 08:17. No TCP proxy on either service |

Two things to know:

* **Speed.** After Railway's own move the old deployment answered 5 to 30 times
  slower than the new one does (`release-2.13.1/performance.md`). If staging
  feels slow, look first whether Railway moved it.
* **The copy of one's data took almost six minutes** from the Mac: 463
  statements, each at least one trip of 0.28 s through the tunnel. With the
  database on the same computer the same copy takes 0.7 s. Run
  `answer_request.py` in a container beside the database.

To go back: connect the source again with
`3ba8ffe3f19c77c49cb1c719fbb89b76e6be2400` (branch
`feat/chatgpt-release-2.12`). The schema is the same, 0047: never a database
downgrade.

## MCP 2.13.1 — deployed 2026-12-22 11:10 UTC (`3ba8ffe3`, deployment `2daaf446`, no migration)

Deployed after CI was green on that exact commit (run 51031502212). Every check
was run from outside over public HTTPS, with fictional accounts made for it.
The calendar was drawn in Chromium and WebKit on a computer, by MITA's own
review page. That is not ChatGPT and not an iPhone.

| Step | Result |
|---|---|
| Before | 10:32 UTC: `build_fingerprint.py` from a checkout of `374da23a`: MATCH on all nine fields. 11:07 UTC: the same commit, schema 0047 and deployment `531b7c3b`; no staged change, no TCP proxy, one replica |
| Access | The owner's brief allowed one temporary SSH key "only if genuinely necessary … Remove it immediately after completion". It was necessary for what the CLI and HTTPS cannot do: deleting the test accounts, comparing every account's rows before and after, and the OAuth checks that make their own user. Key `mita-staging-2131`; no key was registered before. The way in was SSH through the Postgres container, never a TCP proxy |
| Database | Read only: alembic 0047, 25 accounts (two of them made for these checks), a digest of every account's rows, the rights of `mita_mcp` (the same as after 2.13.0). No migration was run |
| Accounts on the old build | 11:08 to 11:10 UTC, still on 2.13.0: two fictional US accounts signed up through the page. One is ordinary (a budget, a schedule, a payment, an expense, California, a yearly income). The other said "I'd rather not say where I live", and 2.13.0 left its state stored. And a separate OAuth connection (34 checks) |
| Deployment | The service's source was pinned to `3ba8ffe3f19c77c49cb1c719fbb89b76e6be2400` at 11:10:12 UTC, and `/health` answered with the new build at 11:10:39. Deployment `2daaf446-2af3-46b7-a775-712b4a451223`, SUCCESS. No migration |
| Build | `build_fingerprint.py --expect-commit 3ba8ffe3…`: MATCH on all nine fields (2.13.1, schema 0047, component v9 `b314ad7a…` as before, payload 3, 30 tools `a7c544c8…`) |
| Across the deployment | The two accounts made on 2.13.0, used by 2.13.1: every field of seven reads is the same, the old connection still works, no setup questions again. Then the state was forgotten on request: only the state left the profile, asking again changed nothing, and the next preview names no state. The state that 2.13.0 had left behind did not come back when the United States was confirmed again. **98/98**. The separate OAuth connection after the restart: **24/24** |
| Release smoke | `smoke_release_212.py`: **215/215**. Among them: a client is offered `only_this_month` and `forget_us_state`; winter tires for this month only are in December's saved plan and not in January's; a state and its deletion in one call are refused; 5,200 / 5,000 / 500 is refused, 300.00 over, and the goal is still 500 |
| Calendar | `calendar_widget_review.py --axe`: **90/90**. Chromium and WebKit, 320 to 1280 px, light and dark |
| Every tool, two people, reconnect | `e2e_v2.py`: **86/86** |
| Refusals | `staging_failure_modes.py`: **25/25**, the per-IP limits included |
| 23 expenses in one call, nothing else running | 6.5 s inside the service, 6.8 s seen from outside. On the machine before it took 14.5 s with the same code (`release-2.13.1/performance.md`) |
| Logs | 11:10 to 11:15 UTC, 733 records: 728 info and 5 warnings that the checks cause on purpose (3 refused registrations, 2 replayed refresh tokens). No error, no 5xx answer, no address, token or amount. The copy was deleted |
| Clean-up | Every account made for the checks was deleted, five of them with the new `scripts/mcp/delete_account.py`. The other 23 accounts have the same rows as before by digest, the owner's included. What remains is tied to no account: 47 rows of usage statistics and 6 more registrations of the ChatGPT client |
| Access removed | 11:20 UTC: the key was removed from Railway by its fingerprint, from the agent and from this Mac, and the tunnel was stopped. The list of keys is empty, as it was before. No TCP proxy on either service |

To go back: connect the source again with
`374da23aa745df435c4a4422a5abb23f926fbc6b` (2.13.0). The schema is the same,
0047: never a database downgrade.

## MCP 2.13.0 — deployed 2026-12-22 07:07 UTC (`374da23a`, deployment `531b7c3b`, no migration)

2.13.0 was deployed on 2026-12-22 at 07:07 UTC, after CI was green on that
exact commit. Every check was run from outside over public HTTPS, with
fictional accounts made for it. The calendar was drawn in Chromium and WebKit
on a computer, by MITA's own review page. That is not ChatGPT and not an
iPhone.

| Step | Result |
|---|---|
| Before | 07:05 UTC: 2.12.0, `e17c252d`, schema 0047, deployment `d1d279fe`; `build_fingerprint.py` from a checkout of that commit: MATCH on all nine fields. No staged change, no TCP proxy, one replica. Nobody had changed staging since the check of 06:12 UTC |
| Access | The owner allowed one temporary SSH key, `mita-staging-212`, for this check and this deployment (brief §6). No key was registered before. It was needed for three things the CLI and HTTPS cannot do: deleting the test accounts, comparing every account's rows before and after, and the OAuth checks that make their own user. The way in was SSH through the Postgres container, never a TCP proxy |
| Database | Read only: alembic 0047, 23 accounts, a digest of every account's rows. The rights of `mita_mcp` are the same as `mcp_service_role.sql` gives (39 entries compared), so 0047 was applied with its grants. No migration was run |
| An account on the old build | 07:06 UTC, still on 2.12.0: a fictional US account signed up through the page (Fuel $200, $42 spent, $158 left; $585 left to spend) and a separate OAuth connection (34 checks) |
| Deployment | The service's source was pinned to `374da23aa745df435c4a4422a5abb23f926fbc6b` at 07:07:04 UTC, and `/health` answered with the new build at 07:07:31. Deployment `531b7c3b-ff70-4acc-a1ae-7f0cbea2b111`, SUCCESS. No migration |
| Build | `build_fingerprint.py --expect-commit 374da23a…`: MATCH on all nine fields (2.13.0, schema 0047, component v9 `b314ad7a…`, payload 3, 30 tools) |
| Across the deployment | The account made on 2.12.0, read by 2.13.0: every field of seven reads is the same, the old connection still works, no setup questions again, and the v8, v7 and v5 addresses open the new calendar. Then 2.13's own writes on it. **63/63**. The separate OAuth connection after the restart: **24/24** |
| Release smoke | `smoke_release_212.py`: **193/193**. Among them: Fuel 200 leaves 158, 155 and 200 on every surface; 5,200 / 5,000 / 500 is refused, 300.00 over, and the goal is still 500; a new schedule is named and no bill is blamed |
| Calendar | `calendar_widget_review.py --axe`: **90/90**. Chromium and WebKit, 320 to 1280 px, light and dark: nothing cut, no console error, no axe violation; the saved image. Picture: `review/calendar-v9/staging-390.png` |
| Every tool, two people, reconnect | `e2e_v2.py`: **86/86** |
| Refusals | `staging_failure_modes.py`: **25/25**, the per-IP limits included |
| Logs | 07:07 to 07:10 UTC, 619 records: 614 info and 5 warnings that the checks cause on purpose (3 refused registrations, 2 replayed refresh tokens). No error, no 5xx answer, no address, token or amount. The copy was deleted |
| Clean-up | Every account made for the checks was deleted. The same 23 accounts before and after, every account's rows identical by digest, the owner's included. 47 rows of usage statistics remain; none is tied to an account or a session |
| Access removed | 07:13 UTC: the key was removed from Railway by its fingerprint, from the agent and from this Mac. The list of keys is empty, as it was before. No TCP proxy on either service |

To go back: connect the source again with
`e17c252d949e91d646e8c62d935b3c81a550b32e`. The schema is the same, 0047:
never a database downgrade. Rehearsed locally on 2026-12-22
(`release-2.12/rollback.md`).

## MCP 2.12.0 — deployed 2026-12-21 19:33 UTC (`e17c252d`, deployment `d1d279fe`, alembic 0047)

Checked from outside, read-only, on 2026-12-22 (06:12 UTC): `/health` ok,
2.12.0, commit `e17c252d949e91d646e8c62d935b3c81a550b32e`, schema `0047`,
component v8 `d57c4d9c…`, payload 3, 30 tools; `build_fingerprint.py
--expect-commit e17c252d…`: MATCH on all nine fields. Deployment
`d1d279fe-9805-4bca-a07b-b660da7f13e3`, SUCCESS.

**Not recorded here:** who applied 0047 and how, and whether a backup was made
before it. The deployment is not from a session that kept this file.
`/health` answers ok only when `mita_mcp` can see every table and column that
0047 added, so the migration and its grants are in place. **Never apply 0047
again.**

The owner then used this build by hand in ChatGPT: a new account from zero,
the questions, a saved budget, and the suggestions in the calendar.

Before it, on 2026-12-19, the operation of `release-2.12/staging-preflight.md`
had stopped at its first access step: registering the temporary key
`mita-staging-212` was refused by that session's permission system. Nothing
on staging was read or changed then.

## MCP 2.11.0 final sprint — deployed 2026-12-10 16:21 UTC (`38a3e6f`, deployment `f3af946d`, alembic 0046)

Owner brief of 2026-12-09 ("FINAL RELEASE SPRINT"): a STAGING-ONLY deployment
and the additive migration after green tests, a verified backup and restore
and a documented preflight (`staging-preflight-2.11.0-final.md`, written before
any access). Code `38a3e6f5bb389571d14b976db8a054ba395c81c6`: F-2 fixed in the
ledger, calendar v7, never a budget divided by days; CI green on both runs
(push 48584890131, pull request 48584953182: Backend, Mobile, MCP).

| Step | Result |
|---|---|
| before | Live `ae95f9c` / `f579a497` SUCCESS; no staged change; **no TCP proxy** on either service; no SSH key; `/health` ok 2.11.0. The working directory is linked to production: every command named the staging project, environment and service |
| access | Temporary ED25519 key `mita-staging-2110c` (`SHA256:eW4TCqZNXfQoAPhJR5HxJC6Lvj+rwmtW+E542wYk48Q`) in a dedicated agent in the scratchpad (`~/.ssh` untouched), registered by its agent comment; private SSH config; `ssh -L 127.0.0.1:15432:localhost:5432` through the staging Postgres container |
| target | PostgreSQL 18.6, system identifier `7692536193956495422`, alembic `0045`, 47 tables, 30 MB; 23 accounts, 147 expenses (142 live), 5,600 plan rows, 61 saved payments, 80 own lines, 7,047 observations; no transaction open over 60 s |
| owner's account | Found by its stated facts (income 2,000; saved payments 30/70/270): exactly one; the address kept in a 0600 file, never printed. Fingerprint before: November 180 plan rows, 19 live expenses, 3 saved payments (`chatgpt`), 5 own lines |
| backup | `pg_dump -Fc` → `/var/lib/postgresql/data/mita-backups/pre-2110-0046-20261210.dump` (553,777 bytes, sha256 `e95c689ab940472f…`, 392 entries, 0600). Restore test into `mita_restore_test_2110c`: restore ok, row counts identical in all 47 tables, money identical (expenses 11,506.19 / live 10,415.20; plan 92,230.86; saved payments 15,295.00; 7,047 observations); dropped |
| migration | `alembic upgrade 0046` as the owner role through the tunnel, `lock_timeout=5000`, 16:20:46–16:20:53 UTC. Post-check: alembic `0046`; `mcp_user_profiles.children_under_14` smallint NULL with its CHECK; 0 non-NULL; row counts and money identical to the backup; `mita_mcp` may read and update the column (table grant) |
| deploy | `connect-service-source` → `38a3e6f…`; deployment `f3af946d-da56-42a8-9325-9dbc108a1f09` SUCCESS; `/health` ok 2.11.0. Rollback: re-pin `ae95f9c` (ignores the column) |
| ingestion | In-region, inside the MCP container, as `mita_regional_ingest` (temporary LOGIN from a locally computed SCRAM verifier; the URL sent on stdin), `--provider eurostat`. Run 1: `ilc_di01` +1,064, `hbs_str_t223` +875, `hbs_exp_t133` +355, `prc_hicp_aind` +768 (CP00/CP111), `prc_hicp_minr` +252 new months and 23 values revised by Eurostat; 0 rejected. Run 2: everything unchanged. Role back to NOLOGIN, password NULL; local secrets deleted |
| data | 10,361 observations; 0 without an https source, 0 amounts without a currency, 0 Eurostat rows for US/JP/GB. Source periods: `ilc_di01` to 2025 (Bulgaria: 8 cut-offs each for 2025 and 2024), household budget survey 2020, `prc_hicp_aind` to 2025 |
| checks (public HTTPS, fictional accounts) | `e2e_v2.py` **86/86** (its account deleted) · the owner's script rehearsed (`acceptance-final-2.11.0.md`, A–J) **54/54**: Fuel €200 every Saturday = 4 × 50.00; on 10 Dec the Saturdays ahead 66.67 / 66.67 / 66.66 (the 5th passed unspent), no 6.45 anywhere; the calendar text leads with "Available to spend", no average a day; component v7 served byte for byte, the daily average off by default; €70 recorded as `gas` → Fuel 200.00 / 70.00 / 130.00, no `gas` line, Saturdays 30.00 / 50.00 / 50.00; Entertainment €120 twice a month on Saturdays = 60.00 on 12 and 26; the 12th = Entertainment 60.00 + Fuel 30.00; rent 600.00 held, savings 200.00 kept, plan 1,759.60 (40.40 unallocated, not spread), money available 889.60 = plan − 200 − 600 − 70; status = calendar; a new connection signs in and sees the same; account deleted · `staging_failure_modes.py` **25/25** |
| logs | Deployment `f3af946d`: 222 lines, 218 info, 4 warnings (3 "oauth register rejected redirect", 1 "refresh token reuse": the fail-closed tests), **no error**; no token, bearer, database URL, e-mail address or amount |
| owner's account after | **Identical** in every digest and count (alembic 0045 → 0046 only) |
| revocation | Tunnel closed; key removed (`railway ssh keys list` → "No SSH keys registered with Railway."); agent stopped; key, SSH config, known_hosts, the address file and helpers deleted. No TCP proxy opened. Production, `main` and the PR merge untouched |

Left on staging: 23 accounts (two operator accounts of 29–30 November still
await a clean-up authorised separately), the dumps of earlier releases and
`pre-2110-0046-20261210.dump`, the regional data, `mita_regional_ingest`
NOLOGIN.

## MCP 2.11.0 MB-1 / ME-2 / ME-3 re-pin — deployed 2026-11-30 18:46 UTC (`ae95f9c`, deployment `f579a497`)

Owner authorisation 2026-11-30, staging only: deploy `ae95f9c` (no migration
expected); re-run the financial smoke tests, the calendar rendering, the
authorization checks and the month-end regression; the listed financial
scenarios; temporary database access **solely** to identify and retire the
two fictional accounts whose passwords appeared in an earlier report (exact
identities first, real users and the seeded reviewer account preserved, the
backup procedure, no unrelated write, the access revoked and deleted); fresh
fictional acceptance accounts with credentials outside Git, logs and chat;
the acceptance script for 1 December; ChatGPT's cache. No merge, no
production change, no new MITA version, no feature.

| Step | Result |
|---|---|
| before | `7007919d` on `7893eca`; nothing staged; no TCP proxy on either service; no SSH key on the owner's Railway account. One old-rule account (`rel211-monthend-…`, its five bills and November budget saved on 29 November) read through MITA's tools: held 1,105.00 in November, average 0.00 on the last day |
| deploy | `connect-service-source` → `ae95f9cae7566508ba6322f369b957de78a6c586`; deployment `f579a497-a561-4b40-a7e1-e50370f39dc1` **SUCCESS 18:46:59 UTC** (container 18:46:51, application startup complete 18:46:53) |
| health | `/health` 200 `{"status":"ok","service":"mita-mcp","version":"2.11.0"}`: the readiness check, as `mita_mcp`, finds every required table and 0045's two columns. No migration ran (the commit's head is 0045) |
| component | `ui://mita/financial-calendar-v5.html` served byte for byte = the file at `ae95f9c` (sha256 `c0d3173536001de40d0b72e3a688aef7366dd6257b281faa57125bb4f6d23d1f`, 160,126 bytes, with `lastDay`) |
| startup logs | 147 lines to 18:55 UTC, all info: container start, logging configured, server started, startup complete; no error, warning, e-mail, token, password or amount |
| an old-rule plan after the deploy | The same account, read again (nothing written): plan **2,720.00 unchanged** (no rewrite); held **1,105.00 → 600.00** (the rent only) in the forecast and the calendar alike; left today **1,115.00 → 1,620.00**; average **0.00 → none**; ≈ for today **0.00 → 1,115.00** (not capped); recurring: the four others no longer due in November (next dates in December). Limit, documented in `month-end-2.11.0.md`: the four stale bill lines (505.00) are still listed under Bills & commitments with their planned amounts, held by nothing, until that month is saved again. Only plans saved through ChatGPT before `ae95f9c` in a month where a bill was saved after its day have such lines: staging only — production has none |

Database step (owner-authorised for the two exposed accounts only):

| Step | Result |
|---|---|
| access | Temporary ED25519 key `mita-staging-2110b` (`SHA256:N3cLpbpPkoPEECmeyTkXI/9xeqd2e870QHT5jPJwLXY`) in a dedicated ssh-agent (`~/.ssh` untouched, `known_hosts` unchanged), registered by its agent comment (the CLI refuses a file path; an agent socket in the scratchpad is too long for a Unix socket, so the agent used the system temporary directory). `railway ssh` into `Postgres`, every command naming the staging project, environment and service; `psql` / `pg_dump` inside the container; no tunnel, no TCP proxy |
| target | Database `railway`, PostgreSQL 18.6, system identifier `7692536193956495422`, alembic `0045`, 15 accounts, no transaction open longer than 60 s |
| identify (read only) | By the exact addresses' md5 digests, computed locally (no address in any command): exactly two — `a04575d7-0528-4a56-90b7-878688a8d6b8` (`rel211-monthend-…@example.com`, created 2026-11-29 18:05:21 UTC) and `c80f828b-f869-43ee-ac73-79b74f784928` (`rel211-cachecheck-…@example.com`, 18:08:58 UTC). Their rows: 321 plan rows, 5 saved payments, 9 budget lines, 5 idempotency records, 4 refresh tokens, 2 profiles, setup answers and analytics identities; no expense. Their 4 OAuth clients were used by no other account. The other 13 accounts — 3 real addresses (withheld), the seeded review account, 9 fictional — were not touched |
| backup | `pg_dump -Fc` onto the volume: `/var/lib/postgresql/data/mita-backups/pre-retire-2110b-20261130.dump` (441,691 bytes, sha256 `bd2c8ab1e7d3db74…`, 392 entries, 0600). Restore-tested into `mita_restore_test_2110b`: 49 tables, row counts identical; money identical (expenses 6,925.99; plan 103,882.02; saved payments 10,130.00; 836 usage events); the temporary database dropped |
| retire | One transaction (`lock_timeout` 5 s) that refuses unless the targets are exactly two `^rel211-(monthend\|cachecheck)-[0-9a-f]{6}@example\.com$` accounts created on 29 November. Deleted: their 4 OAuth clients, 321 plan rows, 5 saved payments and the 2 users (the rest by cascade); no expense, goal or redistribution event existed. Checked inside the transaction: no row of either id in any of the 38 tables with a `user_id` column. 13 accounts remain |
| other accounts | Digests of every other account's rows in all 38 user-linked tables, of the 13 other users and of the 23 other OAuth clients: **identical** before and after. Money after: expenses 6,925.99 (unchanged), plan 65,662.02 (−38,220.00: the two retired plans), saved payments 9,025.00 (−1,105.00: the retired month-end account's five bills) |
| revocation | Key removed (`railway ssh keys list` → "No SSH keys registered with Railway."); agent stopped; key and agent files deleted; the retired accounts' local credential files deleted. No other database write; no TCP proxy |

Checks (public HTTPS, fictional accounts, at most 5 sign-ups an hour per IP):

| Check | Result |
|---|---|
| 30 November, the month's last day — the operator's month-end account (scratch `staging_lastday_check.py`; its two payments are refused by design, nothing recorded) | **167/167.** Tools agree: held 600.00 (the rent, due today), left today 1,115.00, `safe_daily_limit` and `average_per_day` none, ≈ 1,115.00 for today (not capped), plan 2,215.00 in status, forecast and calendar, the preview again 600.00 / 985.00 / 2,215.00; the rent "on the 31st" on 31 Dec, 31 Jan, 28 Feb, 30 Apr; "I paid the car loan, 270" on 30 November is **not** linked to 15 December (refused: ChatGPT asks); an explicit 15 November date refused. Rendered from staging's component — Chromium and WebKit, 320 (light and dark), 360, 390, 430, 560, 900 px: "€1,115.00 left today · the month's last day, so there is no average a day", one pill (≈1115 / ≈1,115.00), "not applicable — no day after today", no zero average anywhere, nothing cut, axe clean, PNG with "n/a — last day". The **7893eca template** fed the same payload (a stale ChatGPT cache): no zero average, no NaN or error — it shows "€0.00 spent of €2,215.00 planned" instead of "left today" |
| `e2e_v2.py` (30 November) | **79/79** (no database access: the analytics audit and clean-up not run) |
| fail-closed checks (`staging_failure_modes.py`'s 25, from a scratch copy that signs its user up through the page instead of a database INSERT, and leaves it) | **25/25** (+ 7 sign-up checks): invalid bearer, three hostile redirect URIs, PKCE, code and refresh replay, refresh family revoked, scope widening, profile-only token on a finance tool, smuggled `user_id`, 26 published tools, read-only annotations, no money-movement tool, `/authorize` 429 and forged `X-Real-IP` / `X-Forwarded-For` in the same bucket. An independent read-only review confirmed the 25 checks are textually identical to the original's; the copy leaves its account with **two** OAuth clients (the sign-up's and the checks') and, like every account the operator's helper signs up, the usage box ticked (its events are linked and deleted with the account) |
| 1 December, the month change (scratch `staging_dec1_check.py`; the owner's month-end account read only, the operator's identical account written) | **38 of 42.** Both accounts on 1 December: November ended with the rent only — held 600.00, **overdue** (unpaid), left 1,115.00, no average, nothing of the other four; December's five bills on 5 (upcoming), 15, 20, 25 and 31 (later); no December budget in status, forecast or calendar (not generated, nothing estimated or copied); nothing recorded in November or December; a December preview 1,105.00 of bills, 480.00 unallocated; the owner's account answers exactly as the operator's. Writes (operator's account): "I paid the car loan, 270" on 1 December **linked by itself to 15 December** (paid early in its first month: outstanding 0.00), the same call retried wrote nothing (one 270.00 expense); a phone payment dated 30 November **refused** (an earlier month: ChatGPT asks), an explicit 5 November refused. The last-day account (Pacific/Pago_Pago) at 01:4x Sofia: still 30 November there — €1,115.00 left today, no average, ≈ 1,115.00; rendered (WebKit 390, Chromium 900): the hero, one pill, "not applicable — no day after today" in fullscreen. The cache-check account: ≈ 1,129.03 (not capped), Restaurants ≈ 161.29, every pill whole and ≥ 8 px at 320/360/390/430/900 px on both engines, axe clean at 320. **The 4 failures are one finding, G2-W2:** `get_recurring_expenses` lists the payments by their stored first date (`app/mcp/queries/recurring.py:76`), so on 1 December the rent (stored 30 November, next due 31 December) comes first; every next date and amount is right (ME-3) |
| 1 December, the owner's parts 1–5 rehearsed (scratch `staging_rehearsal_dec1.py`, a new Sofia account driven through the tool calls ChatGPT makes) | **72/72**: every figure of `acceptance-release-2.11.0.md` parts 1–5 (1,115.00 / 1,105.00 / 37.17 / 35.97; 76.50 / 1,038.50 / 33.50; 978.50; 835.00; 858.50 / 28.62 capped; 715.00; one 120.00 expense; "unchanged"; rent 31 Jan / 28 Feb), part 4 rendered from staging's component (WebKit 390 light and dark, Chromium 320 and 900 light and dark: ≈32 / ≈31.57 from today to the 31st, the 15th and 20th paid, How is this worked out?, Groceries 245.00 ≈ 7.90 / ≈8, Coffee 1.50, the switch, PNG with and without the average, axe, nothing cut), part 5 (a new connection sees the same figures; another account can use neither reference; no money-movement tool). A dry run the evening before on an account in Pacific/Kiritimati (already 1 December) passed parts 1–3 and 4.3 with the same figures (console output; its evidence file was overwritten by a render-only re-run) |
| independent read-only review of the checks (3 agents, no script run) and a read-only re-check (scratch `staging_recheck_dec1.py`, 1 Dec 18:43 UTC) | The review found no false PASS in a money figure, and these weaker spots, each now closed or stated: the 30 Nov "no zero average" pattern cannot see a figure and its caption on separate lines — the new template's claims rest on its positive assertions (hero, "not applicable", the pill), the old template's on its recorded hero ("€0.00 / spent of €2,215.00 planned": the month's spending, its only branch with no average) and on no calculation box; the 1 Dec checks' 4 FAILs are list order (G2-W2), not data; the early payment's own result names 15 December, dated 1 December, and the date was 270.00 outstanding before it. **Re-check 47/47:** the last-day account's stored zone is Pacific/Pago_Pago; the cache-check account inline and fullscreen, 31 pills each (≈1129 / ≈1,129.03) and the Restaurants chip drawn (≈161 / ≈161.29), whole and ≥ 8 px at 320/360/390/430/900 px on both engines, axe clean; November (ended) as drawn — "€0.00 spent of €2,215.00 planned", "Left €1,115.00" on a phone, "when the month ended" on a computer, the rent overdue, no average; the rehearsal account: 1 December "526.50" on the card at every width, "527" with the fit note only in fullscreen at 320 px; the 10th "Nothing scheduled" with the average box; the Groceries view 75.00 on the 1st only, 245.00 left. The calculation box shows 978.50 ÷ 31 = ≈ 31.57 — each budget's own average added up (exact division 31.56), as its note says: pre-existing, now said in the owner's script. The last-day window ended at 11:00 UTC on 1 December: part 0 now uses the cache-check account; the last-day display shows next on 31 December |
| `smoke_envelopes_2100.py` (1 December) | **50/50** |
| `smoke_behavioral_270.py` (1 December, inside its 1st–9th window) | **66/66** |
| `calendar_widget_review.py --axe` (1 December) | First run stopped at its 51st check (the harness stops at a failure): on the 1st its first bill "ahead" is the rent due **today**, and the check expected a future date's "plan for the date" while today, like a past date, shows what was spent and recorded ("Bills and commitments recorded: €850.00"). A harness assumption, not the product: the check now accepts today (`scripts/mcp/calendar_widget_review.py`). **Re-run at 01:00 UTC: 81/81** (+ 7 sign-up checks): the bill due today with its state and mark, inline and fullscreen at 320, 360, 390 and 430 px with nothing cut or overflowing, PNG through `ui/download-file` (1080 px), axe ×4 (WCAG 2.2 AA, light and dark), read tools only |
| `e2e_http.py` | Not run: it creates and deletes its user in the database, which was not authorised for it. The authorization code is unchanged since `edb306f`, where it passed 32 + 22 (`git diff edb306f ae95f9c` on `app/mcp/auth`, `server.py`, `ratelimit.py`, `__main__.py`, `runtime.py`, `app/core`, the credential and registration services: empty) |
| logs, 30 Nov 18:46 – 1 Dec 00:17 UTC | 969 lines: 965 info, 4 warnings — the fail-closed checks' three refused redirect URIs and one refresh-token replay; **no error**. Events: `http_request` 579, `tool_call` 301 (non-ok only the checks' deliberate refusals: `add_transaction` validation 10 — the payments before a first date —, `update_transaction` validation 2, `save_monthly_budget` validation 1 — the tampered draft —, forbidden 2 — the read-only grant and the profile-only token), `oauth_client_registered` 31, `oauth_code_issued` 30, `oauth_account_created` 12 (every sign-up accounted for), `oauth_login_failed` 1 (the deliberate wrong password). Every field scanned: no e-mail, JWT, bearer token, password field, database URL or amount. Then 1 Dec 01:00–18:45 UTC (the harness re-run and the re-check): 154 lines, all info, no failed tool call, 1 account created (the harness's), the same scan clean |
| ChatGPT's cache | Not checked by the operator: the Chrome extension was not connected. Part 0 of `acceptance-release-2.11.0.md` checks it (the last-day account shows the `ae95f9c` template's "left today" until 13:00 Sofia on 1 December; the cache-check account the G2-D1 pill any time) |

Left on staging (deleted with the next database-authorised clean-up, with
`e2e_v2.cleanup` and the accounts' OAuth clients; each harness-made account
has the usage box ticked, so its events go with it): for the owner's
acceptance — `rel211b-month-end-…`, `rel211b-last-day-…`,
`rel211b-cache-check-…` `@example.com` (credentials only in
`~/.mita-staging-acceptance`); the operator's — `rel211b-verify-…`,
`rel211b-rehearsal-…` (Sofia) and `rel211b-rehearsal-kiritimati-…`
`@example.com`, `fail_<hex>@example.test` (two OAuth clients),
`v2e2e_<hex>@example.test` ×2 (29 and 30 November), `cal210-…` ×2,
`calendar-review-…` ×3, `g2d1-…` and `ab270-…` ×2; and, older and not the
operator's: an unrecognised `deploy-…` example address (2026-10-28). The
backup `pre-retire-2110b-20261130.dump` joins the earlier dumps on the
volume (delete each once its release is accepted).

## MCP 2.11.0 G2-D1 re-pin — deployed 2026-11-29 17:58 UTC (`7893eca`, deployment `7007919d`)

Owner authorisation 2026-11-29: staging deployment and read-only verification
only — no production change, no merge, no migration, no direct database
write, no new feature. Writes went only through MITA's own tools, on new
fictional accounts.

| Step | Result |
|---|---|
| before | Project `mita-mcp-staging`: one environment (`staging`), services `mita-mcp-staging` and `Postgres`; nothing staged; `4e22b865` on `edb306f` |
| deploy | `connect-service-source` → `7893eca828d80eeb7d477d51fe7a6ae513612d98`; deployment `7007919d-2269-4a9a-891c-9dc782847199` **SUCCESS 17:58:30 UTC**; `4e22b865` removed 17:58:34 |
| health | `/health` 200 `{"status":"ok","service":"mita-mcp","version":"2.11.0"}`: the readiness check, as `mita_mcp`, finds every required table and 0045's two columns. No migration ran (re-pin only; the commit's head is 0045, read as 0045 on 2026-11-24) |
| component | `ui://mita/financial-calendar-v5.html` served byte for byte = the file at `7893eca` (sha256 `028bcf90c69a335a9cee62a85cd8fbb4d2c5e53f5db63db851151bcddd01dba4`, 158,613 bytes, with `fitGuides`) |
| G2-D1 rendered check (scratch, 1 sign-up) | **274/274**: a 4-digit average (1,630.00 a day, "≈1630" on a phone) and a 3-digit one (Restaurants 130.00) on 29 November from staging's own tools and resource; Chromium and WebKit at 320 (light and dark), 360, 390, 430, 560 and 900 px, inline and fullscreen, the filter, the switch: every pill whole, inside its date, under its amount, in its own colours, ≥ 8 px; spent, scheduled, bill and average told apart; axe (WCAG 2.2 AA) at 320 and 900 px, light and dark; PNG from the phone and the desktop: the average in its own pill on today and the date ahead, never added |
| `calendar_widget_review.py --axe` (1 sign-up) | **77/77** (+ 7 sign-up checks): nothing cut or overflowing inline and fullscreen at 320, 360, 390 and 430 px; axe ×4 clean; read tools only (on 2026-11-24: 87 of 89, the two G2-D1 failures) |
| `smoke_envelopes_2100.py` (1 sign-up) | **50/50**, incl. "the served component is this checkout's file" |
| `e2e_v2.py` (1 sign-up, 19:01 UTC — after the hour's 5 sign-ups) | **78/78** (85 with the database audit and clean-up, not authorised) |
| month-end reproduction (1 sign-up) | `month-end-2.11.0.md`: **MB-1 reproduced** — €1,105.00 held in November, four of the five bills absent from the November calendar |
| logs | Deployment `7007919d`, 17:58:22–19:01:28 UTC: 322 lines, **all info**; `http_request` 177, `tool_call` 114 (111 ok; 2 validation and 1 forbidden — `e2e_v2`'s deliberate refusals), `oauth_client_registered` 8, `oauth_code_issued` 8, `oauth_account_created` 6. No e-mail, JWT, bearer token, database URL, password field or any amount the checks used |
| ChatGPT's cache | Not checked by the operator (the Chrome extension was not connected). The owner's part 0 of `acceptance-release-2.11.0.md` checks it first, on the cache-check account |

Left on staging by these checks (deleted with the next database-authorised
clean-up): fictional accounts `g2d1-<hex>@example.com`,
`calendar-review-<hex>@example.com`, the envelope smoke's and `e2e_v2`'s
accounts, and two kept for the owner's acceptance — `rel211-monthend-<hex>`
and `rel211-cachecheck-<hex>` `@example.com` (credentials given to the owner,
not in Git).

## MCP 2.11.0 Gate 2 — deployed 2026-11-24 17:57 UTC (`edb306f`, deployment `4e22b865`, alembic 0045)

Owner brief of 2026-11-21: G0-01 decided as option 1 (no inference of a
payment; the legacy processor stays off; an app "Mark as Paid" later), deploy
the verified Gate 1 commit with migration 0045 — no blind
`UPDATE … SET origin = 'chatgpt'`, a dry run first — and authorise database
access explicitly. Authorised in this session: "Full Gate 2", the backup on
the staging volume only.

| Step | Result |
|---|---|
| before | Live deployment `da577082` (`65adcd9`, 2.11.0 without Gate 1); no TCP proxy on either service; nothing staged; no SSH key. CI green on `edb306f`: push run 44934786784, pull-request run 44934792498 |
| access | Temporary ED25519 key `mita-staging-2110` (`SHA256:aIEHL+cRWIArUEtI1BouqNVZhyEHn72kTIHaOy+ZrBs`) in a scratch agent (`~/.ssh` untouched), registered by its agent comment (`railway ssh keys add --key mita-staging-2110`: the CLI refuses a file path). `railway ssh` into `Postgres` and `ssh -L 127.0.0.1:15432:postgres.railway.internal:5432` through the MCP container, every command naming the staging project, environment and service. **The tunnel dies whenever the MCP container is replaced (a deploy, a restart): reopen it after each** |
| target | Database `railway`, PostgreSQL 18.6, system identifier `7692536193956495422`, 28 MB, alembic `0044`, 47 tables. 13 accounts, 122 expenses (119 live), 29 saved payments, 5 payment links, 74 idempotency records; `scheduled_expenses` with exactly its pre-0045 columns; no transaction open longer than 60 s |
| owner's account | Identified read-only by the stated facts (income 2,000; saved payments 30/70/270; a real address): exactly one. The e-mail stayed in a 0600 file, never printed. Fingerprint before: 180 November plan rows, 19 live expenses, 3 saved payments, 5 own lines, 0 links — the 2.9.0 record of 2026-11-09. `staging_account_fingerprint.py` now digests `scheduled_expenses` by its pre-0045 columns and reports the 0045 columns apart, as it does for 0043 |
| pre-deploy account | One fictional account signed up on `65adcd9`: a profile, a rent "on the 31st" (stored as 30 November by the old code) and one expense; its password and refresh token kept in a 0600 file for the after-deploy checks |
| backup | `pg_dump -Fc` onto the volume: `/var/lib/postgresql/data/mita-backups/pre-2110-0045-20261124.dump` (445,947 bytes, sha256 `5b0b94ff1ec52154…`, 392 entries, 0600). Restore-tested into `mita_restore_test_2110`: row counts identical in all 47 tables, money identical (expenses 9,010.07; plan 32,081.82; saved payments 8,275.00; 792 usage events); the temporary database dropped |
| dry run | `scripts/mcp/scheduled_expenses_0045_dry_run.sql` (read only; the migration's own join; validated beforehand on a disposable database: prediction = result, through a downgrade and re-upgrade). 30 rows, all pending. **28 → `chatgpt`**, each named by ChatGPT's own `add_recurring_expense` record of the same user: the owner's 3, two other real accounts' 7, 18 fictional. **2 → `unknown`**: the seeded review account's rent 1,100 and a one-time insurance 240 dated 23 October, written by `seed_staging_db.py`, which keeps no record. 0 records not an array, 0 ids that do not resolve. One possibly clamped day (the pre-deploy check rent, 30 November): `day_of_month` stays NULL, never guessed. Digest `224eecab2b8b2386…`; 30 rows, 8,275.00 |
| classification | None by hand, and no `UPDATE`. `unknown` and `chatgpt` rows follow the same due-date rule everywhere; only `app` differs (`monthly_obligations.due_dates_in_month`, the processor's filter), and no staging row is an app row (no mobile API runs here) |
| migration | `alembic upgrade 0045` through the tunnel as the owner role, `MIGRATION_DATABASE_URL` with `options=-c lock_timeout=5000`, 17:55:51–17:56:01 UTC. Post-check (`scripts/mcp/scheduled_expenses_0045_post_check.sql`): alembic `0045`; both columns and both CHECKs; `origin` chatgpt 28 / unknown 2 with **the dry run's digest**; `day_of_month` NULL on all 30; 30 rows, 8,275.00 unchanged; `mita_mcp` may read and insert both columns (its table grant covers them: no grant change). The owner's account after it: identical, but for alembic and the 0045 values (3 × `chatgpt`, no day kept) |
| deploy | `connect-service-source` → `edb306f6f6d6403b0447a4670cc1792113d6d8eb`; deployment `4e22b865-5f3c-43ff-b77f-a5e163a10097` created 17:56:50, **SUCCESS 17:57:32 UTC**; `/health` 200 `"version":"2.11.0"` (ready: the 0045 columns are visible to `mita_mcp`). `da577082` removed; rollback: re-pin `65adcd9` (it ignores both columns) |
| logs | Deployment `4e22b865`, 17:57:26–18:29:16 UTC: 657 lines, 651 info, 6 warnings (4 "oauth register rejected redirect", 2 "refresh token reuse": the fail-closed tests), **no error**. Events: `http_request` 381, `tool_call` 211, `oauth_client_registered` 14, `oauth_code_issued` 14, `oauth_account_created` 7 (the checks'), `oauth_login_failed` 1 (the deliberate wrong password, reason `invalid_password`). Every field scanned: no e-mail, JWT, bearer token, database URL, amount the checks used, or the pre-deploy account's address or password |
| clean-up | 10 fictional accounts deleted with `e2e_v2.cleanup`, with their OAuth clients: the 8 left by 2.10.0 and 2.11.0 (`ab270-` ×2, `cal210-` ×2, `calendar-review-` ×2, `v2e2e_` ×2), today's pre-deploy account and one account of a run interrupted by the stale tunnel. Every other check deleted its own. 0 fictional accounts and 0 orphan expenses left; 5 accounts remain (the owner's, two other real addresses, the seeded review account, one unrecognised `example.*` address). 4 token-less OAuth clients registered outside the check windows were kept |
| owner's account after | After the deploy, every check and the clean-up: **identical** to after the migration |
| revocation | Tunnel closed; key removed (`railway ssh keys list` → "No SSH keys registered with Railway."); agent stopped; the key, SSH config, known_hosts, the e-mail file and the state files holding passwords or tokens deleted. No TCP proxy was opened. Production, `main` and the PR merge untouched |

Checks (public HTTPS, fictional accounts, at most 5 sign-ups an hour per IP):

| Check | Result |
|---|---|
| An account made before the deploy | Its pre-deploy refresh token still works; a new connection **signs in** to it and sees the same expenses, bills and forecast. Its pre-0045 rent stays on 30 December (a row saved before 0045 keeps its date's day: documented limit) |
| Gate 1 on the new build (same account) | A rent saved now "on the 31st" falls on 30 November and 31 December; a retried save answers `already_created` ("nothing new was written") with one row; a first date contradicting the stated day is refused ("ask the user which is right") |
| **G0-01: an expense recorded in the app, linked in ChatGPT** (`scripts/mcp/smoke_app_link_2110.py --app-in-process`) | **218/218.** The app lays out the month (onboarding), saves rent 800 (`origin = 'app'`) and records the 800 payment: ChatGPT and the app both hold 800 (66.67 a day). `update_transaction(obligation_ref)` on that expense: still one expense in ChatGPT, the app and the database, the same reference, one link; both hold 0.00 (200.00 a day); `get_calendar_month` and the drawn `show_financial_calendar` month show it paid 800.00 once. A retry is `unchanged`; unlinking holds it again in both; relinking releases it. The same for a car loan 270 saved in ChatGPT (`origin = 'chatgpt'`, day 24 kept) and paid in the app. A second account can use neither reference and sees nothing. The app side ran the mobile routes' own functions in process, through the tunnel; the same script passed 219/219 locally against the real mobile HTTP routes |
| `smoke_envelopes_2100.py` | **50/50**: component v5 served byte for byte as the commit's; the average layer |
| `e2e_v2.py` | **85/85**, including the analytics audit and its clean-up |
| `e2e_http.py` | **32 + 22** across a service restart |
| `staging_failure_modes.py` | **25/25** |
| `calendar_widget_review.py --axe` | **87 of 89**. Pass: inline and fullscreen, phone and desktop, light and dark, the category filter, bill dates, PNG through the host and the fallback, 360, 390 and 430 px, axe ×4 (no WCAG 2.2 AA violation), read tools only. **Fail at 320 px (a 360 dp Android's chat column): the "≈" pill "≈120" is clipped**, 6 pills inline and 1 fullscreen. It stays legible, but `.guide` has `overflow:hidden` and `fitText` never shrinks it, so a 4-digit average would lose a digit. Pre-existing in component v5 (unchanged since `65adcd9`); the run of 2026-11-16 and the CI rendered test had averages of at most 2 digits. Owner decision 2026-11-29: fix before submission. **Fixed on the branch on 2026-11-29** (the commit after `a18227f`: `fitText` puts the figure under its "≈", then shrinks the pills as one, never under 8 px; rendered test with 3- and 4-digit averages). Staging still serves `edb306f` until the owner authorises the re-pin (`release-2.11.0-checklist.md` G2-S7) |
| not run | `smoke_behavioral_270.py`: after the 15th its car-loan check cannot hold by design; its link, relink and unlink checks are covered by the G0-01 check above |

Left on staging: the 4 earlier dumps and `pre-2110-0045-20261124.dump` (delete
each once its release is accepted), the regional data, `mita_regional_ingest`
with no login. No fictional account.

## MCP 2.11.0 — deployed 2026-11-16 17:22 UTC (`65adcd9`, deployment `da577082`)

`calendar-guidance-layer.md`: the calendar draws the flexible budgets'
average left per day on today and the dates ahead as a labelled layer apart
from a date's amount — called an average, never a recommendation — with a
switch to hide it; a €1.50 coffee keeps its cents on a phone;
component `ui://mita/financial-calendar-v5.html`, month payload still
version 2, new `summary.flexible_per_day_capped`. **No migration (alembic
stays `0044`), no new table, grant or environment variable, no change to any
stored row.** The release is the re-pin alone — the 2.10.0 runbook:

| Step | How | Access it needs |
|---|---|---|
| 1. CI | Backend, MCP (now including the rendered calendar with Chromium, WebKit and axe, and the container end-to-end step) and Mobile green on the commit | none |
| 2. Isolation | Name the project `mita-mcp-staging`, environment `staging`, service `mita-mcp-staging` in every command (the working directory is linked to production); confirm no TCP proxy on either service and nothing staged | Railway API (read) |
| 3. Deploy | `connect-service-source` → the commit; wait for SUCCESS; `/health` → `"version":"2.11.0"` | Railway API (write, staging service only) |
| 4. Component | `resources/read ui://mita/financial-calendar-v5.html` sha256 = `app/mcp/ui/financial_calendar.html` of the commit; `show_financial_calendar` points at it (checked by the smoke) | public HTTPS |
| 5. Checks (fictional accounts, ≤ 5 sign-ups an hour per IP) | `smoke_envelopes_2100.py` (now also the average layer and v5), `calendar_widget_review.py --axe` (the ≈ pills and the switch in its narrow-screen check), `smoke_behavioral_270.py` (its bill checks need a run on or before the 15th), `e2e_v2.py` | public HTTPS |
| 6. Logs | the deployment's log: no error line; no e-mail, token or amount | Railway API (read) |

Not part of this release, and not authorised for it: database access (the
2.10.0 check accounts and these still await `e2e_v2.cleanup`; the owner's
account is argued untouched — read tools run `SET TRANSACTION READ ONLY` and
the release adds no write path). Rollback: re-pin `8970756` (2.10.0); it
reads the same rows. A ChatGPT that cached v5 keeps it for cards already
drawn; new cards get v4 again.

### What was done (2026-11-16, staging only)

| Step | Result |
|---|---|
| CI | `65adcd9…` green on the push run 43913684647 — Backend, Mobile, MCP (security gate 253 passed; full suite **866 passed** with the rendered calendar on Chromium and WebKit, axe; both `pip-audit`s clean; image built; container end-to-end and its log scan). Pull-request run 43913700081: Backend and MCP green; its Android build failed on a corrupted NDK download on the runner ("Error on ZipFile unknown archive" — the same commit's push run built it) and was re-run. Two CI fixes on the way: the MCP job pinned to `ubuntu-24.04` (`e48a24f`: `ubuntu-latest` became 26.04, which Playwright 1.50 refuses) and two new advisories fixed by raising the lock pins (`65adcd9`: dnspython 2.9.2, opentelemetry-api 1.45.2) |
| isolation | Project `mita-mcp-staging`: one environment (`staging`), two services (`mita-mcp-staging`, `Postgres`); **no TCP proxy on either**; nothing staged; the service's source `teniee/mita_project` @ `feat/chatgpt-auth-ui` pinned to `8970756` (deployment `b1b09ac9`) — as recorded. All calls named the project, environment and service by id |
| deploy | `connect-service-source` → `65adcd9ed314a54e811a157afdf871e95e3e3daa` at 17:21:19 UTC; deployment `da577082-a179-4414-8d7d-a8c0bd791625` BUILDING 17:21:32, **SUCCESS 17:22:15**; `/health` 200 `"version":"2.11.0"` (17:22:14) |
| component | `ui://mita/financial-calendar-v5.html` served byte for byte = `app/mcp/ui/financial_calendar.html` at `65adcd9` (checked by both the smoke and the harness); `show_financial_calendar` points at it |
| checks (public HTTPS, fictional accounts, 3 sign-ups) | `smoke_envelopes_2100.py` **50/50** (17:22) · `calendar_widget_review.py --axe` **81/81** (17:23; 320–430 px nothing cut, axe: no WCAG 2.2 AA violation inline / fullscreen × light / dark, read tools only) · `e2e_v2.py` **78/78** (17:24; 85 with the database audit and clean-up) |
| not run | `smoke_behavioral_270.py`: after the 15th its car-loan check cannot hold by design (a bill saved after its day is listed from its next due date), and it needs two more sign-ups; `e2e_http.py` and `staging_failure_modes.py` (need `--database-url`; `e2e_http` ran in CI against the image); `staging_account_fingerprint.py` (database) |
| logs | Deployment `da577082`, 17:22:09–17:24:13: 206 lines, **all info**; events `http_request` 112, `tool_call` 72, `oauth_client_registered` 5, `oauth_code_issued` 5, `oauth_account_created` 3 (the checks' 3). Scan of every field: no e-mail, JWT, bearer token, authorization code, password, database URL or any amount the checks used |
| owner's account | Not opened, not measured (no database access). The release adds no write path; the calendar tools run `SET TRANSACTION READ ONLY`; the checks used only their own new accounts |
| production, `main`, PRs | untouched; nothing merged |

Left on staging by these checks: 3 fictional accounts — `cal210-<10 hex>@example.test`,
`calendar-review-<8 hex>@example.com`, `v2e2e_<10 hex>@example.test` — with
their 5 DCR clients, beside the 5 of 2.10.0. Delete each with
`e2e_v2.cleanup` the next time database access is authorised, then the
token-less OAuth clients registered on 2026-11-16 after 17:22 UTC.

## MCP 2.10.0 — deployed 2026-11-12 18:28 UTC (`8970756`, deployment `b1b09ac9`)

A budget is not a schedule (`flexible-envelopes-calendar.md`): the calendar
no longer draws a flexible budget's stored daily share on dates; component
`ui://mita/financial-calendar-v4.html`, month payload version 2. **No
migration (alembic stays `0044`), no new table, grant or environment
variable, no change to any stored row.** The release is the re-pin alone.

| Step | How | Access it needs |
|---|---|---|
| 1. CI | Backend, MCP (incl. the container end-to-end step) and Mobile green on the commit | none |
| 2. Isolation | Name the project `mita-mcp-staging`, environment `staging`, service `mita-mcp-staging` in every command (the working directory is linked to production); confirm no TCP proxy on either service | Railway API (read) |
| 3. Deploy | `connect-service-source` → the commit; wait for the deployment to succeed; `/health` → `"version":"2.10.0"` | Railway API (write, staging service only) |
| 4. Component | `resources/read ui://mita/financial-calendar-v4.html` sha256 = `app/mcp/ui/financial_calendar.html` of the commit; `show_financial_calendar` points at it (checked by the smoke) | public HTTPS |
| 5. Checks (fictional accounts, ≤ 5 sign-ups an hour per IP) | `smoke_envelopes_2100.py` (49 checks), `smoke_behavioral_270.py` (66; its bill checks need a run on or before the 15th), `e2e_v2.py` (85), `calendar_widget_review.py --axe` (81) | public HTTPS |
| 6. Logs | the deployment's log: no error line; no e-mail, token or amount | Railway API (read) |

**Not part of this release, and not authorised for it:** database access.
The temporary SSH key of 2.9.0 was for that release only. Without it:

* the fictional accounts the checks create stay on staging until database
  access is authorised again (they are listed under "Left on staging" once
  created; delete each with `e2e_v2.cleanup`);
* `staging_account_fingerprint.py` cannot be run, so "the owner's account is
  identical" is argued, not measured: the release has no migration and no
  write path of its own; the calendar tools run inside `SET TRANSACTION READ
  ONLY`; the checks sign up their own accounts and never hold a token of the
  owner's. To measure it, authorise a key for a before / after fingerprint.

Rollback: re-pin `789bfb6` (2.9.0). Nothing else changes: 2.9.0 reads the
same rows. A ChatGPT that cached the v4 component keeps it for the cards it
already drew; new cards get v3 again.

### What was done (2026-11-12, staging only)

| Step | Result |
|---|---|
| CI | `8970756…` green: run 43219206167 (pull request) and 43219218172 (push) — Backend, MCP including the container end-to-end step, Mobile |
| isolation | Project `mita-mcp-staging`: one environment (`staging`), two services (`mita-mcp-staging`, `Postgres`); **no TCP proxy on either**; the staged patch empty; the service's source `teniee/mita_project` @ `feat/chatgpt-auth-ui`, pinned to `789bfb6`, deployment `20c1191f` SUCCESS — as recorded. All calls named the project, environment and service by id |
| deploy | `connect-service-source` → `89707565a33973d9951cf720d7f253d5dfa3229a` at 18:27:23 UTC; deployment `b1b09ac9-a5b1-4699-8b09-642285af5261` BUILDING 18:27:45, **SUCCESS 18:28:07**; `/health` 200 `"version":"2.10.0"` |
| component | `resources/read ui://mita/financial-calendar-v4.html` sha256 `23c004f199bd6e46…` = `app/mcp/ui/financial_calendar.html` at `8970756`; `show_financial_calendar` points at it |
| checks (public HTTPS, fictional accounts, 5 sign-ups in the hour) | `smoke_envelopes_2100.py` **49/49** (18:28) · `calendar_widget_review.py --axe` **80/80** (18:29; axe: no WCAG 2.2 AA violation inline / fullscreen × light / dark; 81 locally, where its database clean-up check also runs) · `smoke_behavioral_270.py` **66/66** (18:30) · `e2e_v2.py` **78/78** (18:30; 85 with the database audit and clean-up) |
| not run | `e2e_http.py` and `staging_failure_modes.py` (both need `--database-url`; `e2e_http` ran in CI against the built image), `staging_account_fingerprint.py` (database) |
| logs | Deployment `b1b09ac9`, 18:27:58–18:30:43: 287 lines, **all info**, no warning or error; events `http_request` 157, `tool_call` 102, `oauth_client_registered` 7, `oauth_code_issued` 7, `oauth_account_created` 5 (the checks' 5). Scan of every field: no e-mail, JWT, authorization code, refresh token, password, database URL or any amount the checks used |
| owner's account | Not opened, not measured (no database access). The release adds no write path; the calendar tools run `SET TRANSACTION READ ONLY`; the checks used only their own new accounts |
| production, `main`, PRs | untouched; nothing merged |

Left on staging by these checks: 5 fictional accounts — `cal210-<10 hex>@example.test`,
`calendar-review-<8 hex>@example.com`, `ab270-<10 hex>@example.test` (×2),
`v2e2e_<10 hex>@example.test` — with their 7 DCR clients. Delete each with
`e2e_v2.cleanup` the next time database access is authorised, then the
token-less OAuth clients registered on 2026-11-12 after 18:28 UTC.

## MCP 2.9.0 — deployed 2026-11-09 18:13 UTC (`789bfb6`, deployment `20c1191f`)

Owner-authorised release (owner brief of 2026-11-09: "a temporary ED25519
SSH key named `mita-staging-290` exclusively for completing the MITA MCP
2.9.0 release"); nothing public was opened. Code:
`789bfb63534acea566ec8e9cebedbf47008ce8f3` (CI run 42613420776 green:
Backend, MCP including the container end-to-end step, Mobile). `212e74f`
above it changes a test and docs only (CI run 42616413261 green). There is
no migration; alembic stays `0044`.

| Step | Result |
|---|---|
| isolation | Project `mita-mcp-staging`, environment `staging`: only the services `mita-mcp-staging` and `Postgres`, no staged change, **no TCP proxy on either**. Every command named the project, environment and service, because the working directory is linked to production |
| access | Temporary ED25519 key `mita-staging-290` (`SHA256:uLKiWDa68MfXZtAynGr/1qRnwvs1vL5zFFQvyYiM+qI`) in a dedicated agent in a scratch directory (`~/.ssh` untouched), registered from that agent 18:0x UTC. The agent socket path must stay under macOS's 104-character limit. `railway ssh` and an `ssh -L` tunnel through the Postgres container, bound to 127.0.0.1 |
| target | Database `railway`, PostgreSQL 18.6, system identifier `7692536193956495422`, alembic `0044`, 23 MB, 47 tables. 5 accounts (4 after 2.8.0; one created since then, left alone), 51 expenses, 612 plan rows, 12 saved payments, 11 OAuth clients, 5,209 observations (Eurostat and World Bank), `mita_regional_ingest` NOLOGIN |
| owner's account | Identified read-only by the stated facts (income 2,000; saved payments 30/70/270; a real address): exactly one. The e-mail was kept in a 0600 file and never printed. Fingerprint before: November 180 plan rows, 19 live expenses, 3 saved payments, 5 own lines, 0 links, 0 patterns, 0 setup answers, 2.8 profile fields at their defaults |
| backup | `pg_dump -Fc` onto the volume: `/var/lib/postgresql/data/mita-backups/pre-290-20261109.dump` (299,659 bytes, sha256 `e897fd89d37b82b9…`, 392 entries, 0600). Restore-tested into a temporary database: no errors, identical row counts in all 47 tables; the temporary database dropped |
| deploy | `connect-service-source` → `789bfb6…`; deployment `20c1191f-1a0d-45e7-a4a1-90e2289a09be` SUCCESS 18:13:14 UTC; `/health` 200 `"version":"2.9.0"` at 18:13:20. `618cd6d9` (2.8.0) kept for rollback |
| ingestion | In-region, in the MCP container, as `mita_regional_ingest`: `LOGIN PASSWORD` with a SCRAM verifier computed locally, and the job's `DATABASE_URL` sent on stdin. `--provider eurostat` only (no OECD). Run 1: **1,838 new** (`hbs_str_t211` +119, `hbs_exp_t111` 124, `prc_hicp_aind` 1,536, `hbs_exp_t123b` 59), 0 updated, 0 rejected, 23 s. Run 2: everything unchanged (idempotent). Then `NOLOGIN PASSWORD NULL`; the local secret files deleted |
| data | 7,047 observations; 0 OECD rows, 0 rows without an https source, 0 amounts without a currency, 0 Eurostat rows outside its licence. `hbs_exp_t111` currencies are per country and year (EUR 102; BGN, HRK, RON, PLN, CZK, HUF, DKK, NOK, RSD, TRY 2 each; SEK, MKD 1). Bulgaria's inputs are 4,775 / 246‰ / 116.26 → 180.75 |
| checks (fictional accounts, public HTTPS, paced at ≤ 5 sign-ups an hour per IP) | `smoke_regional_290.py` **56/56** (every domain check, including: groceries 78.00 planned, 152.00 referenced; fuel for buyers; no figure for dining out, with the reason; Varna = Sofia; Fuel 200 kept; statistics off gives the same plan; household of 4 = 289–380; USD in Bulgaria and the US get none; no verified local price) · `smoke_onboarding_280.py --expect-statistics` **77/77** · `e2e_http.py` **32 + 22** across a service restart · `smoke_behavioral_270.py` **66/66** · `e2e_v2.py` **85/85** · `staging_failure_modes.py` **25/25** (the `/authorize` 429 and forged headers staying in one bucket) |
| incidents | (1) The first `e2e_http` phase 2 met a transient connection error at its first request right after the restart. Its clean-up removed that test user, and the whole run was repeated after `/health` was steady for 40 s. (2) The behavioural smoke's checks all passed, but its clean-up failed when the tunnel could not open a new forwarding channel. The tunnel was reopened and both accounts were deleted with `e2e_v2.cleanup` |
| known behaviour, preserved, not fixed | Flexible monthly envelopes still appear as daily amounts in the calendar (the next development task). Fictional account with own lines €320 / €200 / €100, November 2026 (30 days): `planned_per_day` **10.67 / 6.67 / 3.33**; every date's `planned_flexible` is 20.65–20.68 with nothing scheduled; `summary.flexible_per_day` 28.19 from the 9th. 2.9.0 does not change it |
| logs | Deployment `20c1191f`, 18:16–19:22: 501 lines, 494 info, 7 warnings (5 "oauth register rejected redirect", 2 "refresh token reuse": the fail-closed tests). No error line. No e-mail, token, location or amount; the one "password" match is the reason code `invalid_password` of the deliberate wrong-password test |
| clean-up | Every account the checks created was deleted: 5 accounts and 11 OAuth clients, as before the release; 0 orphan expenses |
| owner's account after | **Identical** in every table to the fingerprint before the release |
| revocation | Tunnel closed; key removed (`railway ssh keys list` → "No SSH keys registered with Railway."); agent stopped; the private and public key, SSH config, known_hosts, the e-mail file, state files and helpers deleted. Production (`d4c2547c`, 2026-09-29), `main`, PR #287 and Flutter untouched |

Left on staging: 5 accounts, 11 OAuth clients, the three dumps (delete each
once its release is accepted), the regional data (7,047 observations, still
refreshed by hand until a weekly job is approved), `mita_regional_ingest`
with no login and no password.

Rollback: re-pin `601a3d7`. 2.8.0 ignores the new rows; nothing else
changes.

## MCP 2.8.0 — deployed 2026-11-04 23:19 UTC (`601a3d7`, deployment `618cd6d9`)

Owner-authorised release (decision of 2026-11-04/05: "a new temporary Railway
SSH key exclusively for MITA staging"); nothing public was opened. Code:
`601a3d7d96a86eceb88600cea33f16243d74582b` (CI run 41899516821 green: Backend,
MCP incl. the container end-to-end step, Mobile).

| Step | Result |
|---|---|
| isolation | project `mita-mcp-staging` / environment `staging`: services `Postgres` and `mita-mcp-staging` only, no staged changes, **no TCP proxy on either**; production is the separate project `Mita Finance` (`d44d0580`), never addressed |
| access | temporary ED25519 key `mita-staging-280` (`SHA256:6i1rfRz3ncfO75C7xHVMezYc6w+DV1NneDrHSCCcZOg`) in a dedicated agent on a 0700 scratch socket (`~/.ssh` untouched), registered on the owner's account; `railway ssh` with explicit project/environment/service; `ssh -L` bound to 127.0.0.1. Account keys reach every service, so every command named staging explicitly |
| target | database `railway`, system identifier `7692536193956495422`, alembic `0042`, 4 accounts, 13 MB |
| owner's account | identified read-only by the stated facts (income 2,000, savings 500, saved payments 30/70/270, a real address) — exactly one; e-mail kept in a 0600 file, never printed. Fingerprint (`staging_account_fingerprint.py`, now digesting `mcp_user_profiles` by its pre-0043 columns so a migration's added columns cannot look like a change): November 175 plan rows, 7 live expenses, 3 saved payments, 5 own lines, 0 links, 0 patterns |
| backup | `pg_dump -Fc` onto the volume: `/var/lib/postgresql/data/mita-backups/pre-0043-0044-20261105.dump` (186,415 bytes, sha256 `f0511f8126552c54…`, root-only 0600). Restore-tested into a temporary database: no errors, row counts identical across all 43 tables (4 users, 34 expenses, 369 plan rows, 6 saved payments); temporary database dropped. The 2.7.0 dump is still there |
| migrations | `alembic upgrade 0044` through the tunnel as the owner role: 0042 → 0043 → 0044; 3 new tables, 7 new `mcp_user_profiles` columns; row counts unchanged |
| grants | `mcp_service_role.sql`: `mita_mcp` + DML on `mcp_setup_answers`, `SELECT` (only) on `regional_observations`, `UPDATE (country, region)` added to its `users` columns. `regional_ingest_role.sql`: `mita_regional_ingest` with SELECT/INSERT/UPDATE on the two regional tables and the identity sequence, nothing else (cannot read `users`; not superuser); its password was generated into a 0600 file, never printed, deleted after use, and the role set **NOLOGIN** afterwards |
| OECD | **excluded** from this release (owner rule): its terms page refuses automated reads, the API's dataflow metadata carries no licence and is annotated `NonProductionDataflow: true`. Code unchanged; the job simply ran `--provider eurostat` and `--provider worldbank`. A user in the US gets World Bank yearly inflation only |
| ingestion | run 1 (operator machine, through the tunnel): 6 requests, **5,209 observations** inserted (HICP 3,276, PLI 648, HBS 372, electricity 190, gas 150, World Bank 573), 0 rejected. Idempotency: HICP and PLI confirmed unchanged through the tunnel (slow: one round trip per unchanged row from Bulgaria to Singapore), the rest interrupted twice by tunnel drops (the run records were closed as `failed`, nothing partial stored); then the deployed code inside the MCP container (in-region): all 6 datasets, 5,209 unchanged, 0 new, 0 updated, 0 rejected, 28 s |
| provenance | every row has provider, dataset, series key, period, unit kind, classification, licence, provider update time, retrieval time and its HTTPS request; 0 missing sources, 0 amounts without a currency, 0 OECD rows, 0 Eurostat rows for the US; 193 countries |
| deploy | `connect-service-source` → `601a3d7…`; deployment `618cd6d9-681a-4194-9abe-68487713f512` SUCCESS 23:19 UTC; `/health` 200 `"version":"2.8.0"` (readiness needs `mcp_setup_answers` and `regional_observations` visible to `mita_mcp`) |
| checks (fictional accounts, public HTTPS) | `smoke_onboarding_280.py --expect-statistics` **77/77** (26 tools; onboarding stages, setup answers, country from ChatGPT's hint only as a question, personalized vs preliminary previews, no fuel without a car, no rent with a mortgage, variable income, a preview saves nothing, a returning user never re-asked, another account sees nothing; Bulgaria's statistics from Eurostat incl. the electricity price, the US from the World Bank, never Eurostat) · `smoke_behavioral_270.py` **66/66** · `e2e_v2.py` **85/85** (OAuth sign-up, profile, budgets, F-11 lines, expenses, retries, a new connection, history, goal, feedback, negatives, analytics audit) · `e2e_http.py` phase 1 passed (tools/list exactly the 26 published tools, every read tool) + **22/22** after a service restart · `staging_failure_modes.py` **25/25** (incl. the `/authorize` 429 and V7 per-IP buckets) |
| logs | deployment `618cd6d9`: no error line; 6 warnings — 4 "oauth register rejected redirect", 2 "refresh token reuse": the fail-closed tests; no e-mail, location, token, password or name (filter searches, the filter checked against a known term) |
| clean-up | every account the checks created deleted: 4 accounts and 10 OAuth clients (6 with tokens) as after 2.7.0; no orphan rows |
| owner's account after | after the migration, deploy and every check (2026-11-04 ~23:30): **identical** in every data table. By 2026-11-05 16:45 it held 6 more expenses and 2 more November plan rows, all created at 08:11 UTC in one batch — the owner's own use of 2.8.0 in ChatGPT (7 token refreshes of their connection since); 0 rows created during any release window, none of the 175 earlier plan rows replaced |
| revocation | tunnel closed; key removed (`railway ssh keys list` → "No SSH keys registered with Railway."); agent stopped; key files, private SSH config, known_hosts, the e-mail and password files deleted; production (`d4c2547c`, 2026-09-29), `main`, PR #287 and Flutter untouched |

Left on staging: 4 accounts, 10 OAuth clients, both dumps (delete each once
its release is accepted), the regional data (5,209 observations, refreshed
manually until a weekly job is approved), `mita_regional_ingest` NOLOGIN.

Rollback: re-pin `2ab2e0f` (2.7.0 ignores the new columns and tables), or
restore the dump.

**Weekly refresh — prepared, not created (owner approval needed).** A cron
service in `mita-mcp-staging`, same image and pinned commit, start command
`sh -c "python -m app.regional.ingest --provider eurostat && python -m app.regional.ingest --provider worldbank"`,
cron `0 6 * * 1` (UTC), restart policy never, no domain, no volume, no TCP
proxy; one variable `DATABASE_URL` for `mita_regional_ingest` on
`postgres.railway.internal` (after `ALTER ROLE … LOGIN PASSWORD` with a new
generated password) and `ENVIRONMENT=staging`; no MCP secret. Cost (Railway
pricing page, read 2026-11-05: RAM $0.000231 / GB-minute, CPU $0.000463 /
vCPU-minute, egress $0.05 / GB): measured 28 s in-region per run; assuming 1
minute, 0.25 GB and 0.5 vCPU ≈ $0.0003 a run, **≈ $0.001 a month** at 4.35
runs (pessimistic 3 min × 1 GB × 1 vCPU: ≈ $0.009 a month); requests and
database traffic stay on the private network or are inbound. The workspace's
Hobby plan includes $5 of usage a month.

## MCP 2.7.0 — deployed 2026-11-04 07:27 UTC (`2ab2e0f`, deployment `390805cb`)

Owner-authorised release (brief of 2026-11-04): a temporary Railway SSH key,
the staging migrations, the deploy and the checks; nothing public was opened.
`2ab2e0f4f62348d537bc38ee716fcdc5fe9e301c` is the last code commit (CI run
41767979897 green: Backend, MCP incl. the container end-to-end step, Mobile);
`6ab3fb0` above it changes docs only.

| Step | Result |
|---|---|
| access | temporary ED25519 key `mita-staging-270` (`SHA256:r/CjjCaSQAvEOsh5HqXV460vTQhIGiZzfMhTxZrTiCM`), public half registered on the owner's Railway account; `railway ssh` into the Postgres container and an `ssh -L` tunnel bound to 127.0.0.1 only (private network, no TCP proxy) |
| target | database `railway`, PostgreSQL 18.6, system identifier `7692536193956495422`, project `mita-mcp-staging`; alembic `0040`; the two new tables absent; roles `mita_mcp`, `mita_analytics_reader`, `postgres`; 42 public tables, 14 MB (production is PostgreSQL 17 in another project) |
| backup | Railway volume backups need a Pro workspace (refused), so a full logical dump on the Postgres volume: `/var/lib/postgresql/data/mita-backups/pre-0041-0042-20261104.dump` (275,417 bytes, sha256 `86b49c349fab0249…`, 356 entries, data of all 42 tables). Restore-tested into a temporary database on the same server: 0 errors, identical row counts (18 users, 100 transactions, 2,362 plan rows, 42 saved payments); the temporary database dropped. Restore: `pg_restore -U postgres -d railway --clean --if-exists <file>` from `railway ssh` into Postgres. Delete the file once 2.7.0 is accepted |
| migrations | `alembic upgrade 0042` through the tunnel as the owner role (credentials from the Postgres service's own variables via `railway run`, never printed): `0040 → 0042 (head)` |
| grants | `obligation_payments`: SELECT, INSERT, DELETE (UPDATE, TRUNCATE, REFERENCES, TRIGGER: no); `spending_patterns`: SELECT, INSERT, UPDATE, DELETE; indexes `uq_obligation_payments_transaction`, `ix_obligation_payments_user_due`, `ix_obligation_payments_obligation_due`, both primary keys; foreign keys and checks as in the migrations; both tables owned by `postgres` |
| owner's account | identified read-only by the stated facts (income 2,000, savings 500, saved payments 30/270/70) and a real address — exactly one; the €60 transportation expense present. Per-table digests (users, transactions 7/7 live, November plan 175 rows, 3 saved payments, profile, 5 own lines) **identical** before the migration, after it, after the deploy, after every check and after the clean-up; 0 linked payments and 0 stated patterns (nothing linked or inferred) |
| deploy | `connect-service-source` → `2ab2e0f…`; deployment `390805cb-8188-45ba-9cf6-3d1e4fa3a2e8` SUCCESS 07:27 UTC; `/health` 200 `"version":"2.7.0"` (the readiness check needs both new tables visible to `mita_mcp`) |
| component | `resources/read ui://mita/financial-calendar-v3.html` sha256 `175b2aae26ca8dd3…` = `app/mcp/ui/financial_calendar.html` at `2ab2e0f`; `show_financial_calendar` points at it |
| checks (fictional accounts, public HTTPS) | `smoke_behavioral_270.py` 66/66 (25 tools incl. `save_spending_patterns`; patterns inserted/unchanged/updated; planned Wednesdays; proposed fuel dates; medical insurance left out with the freed money; preview = save; the €60 car part leaves the car loan unpaid; linked, relinked, capped, unlinked; pace flags; calendar = forecast; another account refused the reference) · `e2e_v2.py` 85/85 (OAuth sign-up, profile, rent, preview/save, F-11 own line, expenses, retry, past months, new connection, history, goal, feedback, negatives, analytics audit) · `calendar_widget_review.py --axe` 82/82 (320/360/390/430 px and desktop, light/dark, axe clean ×4, PNG through the host and the fallback, read tools only) · `e2e_http.py` 31 + 21 across a service restart · `staging_failure_modes.py` 25/25 (incl. V7 per-IP limits) |
| logs | 415 lines of `390805cb`: 409 info, 6 warnings (4 "oauth register rejected redirect", 2 "refresh token reuse": the fail-closed tests); no error-level line, no permission error, no e-mail, token, amount or line name |
| clean-up | every account the checks created deleted; the 14 earlier fictional accounts (bills-smoke ×2, calendar-review ×4, personal ×6, v2e2e ×2) deleted in one transaction with the 18 OAuth clients only they used (none shared with a kept account); no orphan rows. Tunnel closed; key revoked (`railway ssh keys` → none registered) and both local key files deleted; no TCP proxy on either service; production (`d4c2547c`, 2026-09-29) and `main` (`27ed25d`) untouched |

Left on staging: 4 accounts (the owner's, one other real address, the seeded
`staging-review@example.test`, one unrecognised `example.*` address — kept),
10 OAuth clients (6 holding tokens, 4 token-less — kept: a client used by a
live ChatGPT connection must never be deleted by guess), the backup file
above.

Rollback: re-pin `c5a317c` (2.6.0 ignores the new tables; any month saved
under 2.7.0 must be saved again under 2.6.0 first), or restore the dump.

## MCP 2.6.0 — deployed 2026-11-03 (`f59401b` 17:33 UTC, then `c5a317c` 17:58 UTC, deployment `62d3a0d1`)

The redesigned calendar on a new component URI, `ui://mita/financial-calendar-v2.html`
(ChatGPT's cache key, so ChatGPT fetches it instead of a cached v1); calendar
lines carry `replaces`. CI green: run 41682268134 (`f59401b`) and 41686073137
(`c5a317c`). No migration, variable or grant change. Verified over public HTTPS
with new fictional accounts:

| Check | Result |
|---|---|
| `/health` | `"version":"2.6.0"`; deployment `62d3a0d1` = `c5a317c2401e74194ebb26e58f42064d5c09099a` |
| the served component | `resources/read ui://mita/financial-calendar-v2.html` sha256 `4cb69f291cad9701…` = the commit's `app/mcp/ui/financial_calendar.html`; `show_financial_calendar` points at it (`_meta.ui.resourceUri` and `openai/outputTemplate`) |
| live, per user | two new accounts with different facts get different calendars (A: plan 1,854.00, held 370.00, 36.44 a day, its three bills and lines; B: plan 2,719.00, held 900.00, 56.26 a day, its rent only); an account without a budget gets "not generated" and no one's data; a Fuel change 200 → 250 shown in the preview, saved, and read back over a new connection |
| calendar harness with axe | 77/77 on `c5a317c` (75/75 and 77/77 on the earlier deployments) |
| bills smoke | all checks pass, the same figures as on 2.5.0 |
| `e2e_v2.py` | 78/78 on `f59401b` (server code identical in `c5a317c`) |
| logs | `148b5467`: 240 + 139 lines, `62d3a0d1`: 195 + 108 lines — no e-mail, token, bill or line name, amount, password, database URL; no error-level line; one 429 (the sign-up limit refusing a 6th new account within the hour, as designed) |

Screens rendered from staging: `review/calendar-v2/` (local MCP Apps host,
not ChatGPT).

## MCP 2.5.0 — deployed 2026-11-02 22:39 UTC (`fad9110`, deployment `ef108adc`)

Bills planned in full on their due dates, a bill's money following its
payment, bill lines never donors, bill states and five-day reminders in the
calendar (`bill-due-dates.md`). CI run 41536239112 green on `fad9110`
(Backend, MCP incl. the container end-to-end step, Mobile). No migration, no
variable change, no new grant (the ledger rebuild reads `scheduled_expenses`,
already granted to `mita_mcp`). Rollback: re-pin `0af8435` (see
`bill-due-dates.md` §10).

Verified over public HTTPS only (the temporary database proxy was not opened
this time — an automated permission check refused it), with new fictional
accounts:

| Check | Result |
|---|---|
| `/health` | `"version":"2.5.0"` |
| bills smoke (scratch script, a fictional copy of the owner's month plus a bill due today and one in two days) | all checks pass: due dates 10/15/25 Nov and today; 15 Nov = everyday + 270.00; 20–24 Nov carry no bill money; states due_today / upcoming (2 days); reminders = those two; before payments plan 2,000.00, held 404.99, left 1,095.01, 40.56 a day; after recording 9.99 on time, 25.00 two days early and 100.00 of the car loan early: held −134.99, left and the daily figure unchanged, no redistribution note; status = forecast = calendar; an everyday overspend still rebalances, bills and the user's lines keep their money — identical figures to the local run |
| `e2e_v2.py` | 78/78 (its analytics audit and clean-up need the database: skipped) |
| `calendar_widget_review.py` with axe | 75/75 (axe 0 violations ×4; 320/360/390 px nothing cut off; reminders, bill marks, the bill date, the bills card; PNG through `ui/download-file` and the fallback; read tools only) |
| logs of `ef108adc` | 212 deploy + 117 HTTP lines: no e-mail, bearer token, JWT, bill name, amount, password, database URL or code/token query string; no error-level line |

**Not run (need database access, owner decision):** the read-only snapshot of
the owner's account before/after, `e2e_http.py` (it creates its user directly
in the database; MCP CI ran it on the built image), `staging_failure_modes.py`,
and deleting the fictional accounts below. No migration or script touched
the owner's rows: their saved November plan changes only through their own
writes (an expense recorded or a budget saved), as `bill-due-dates.md` §8
describes.

## Credential rotation (done 2026-10-23, after Railway's security incident)

Railway disclosed on 2026-10-21 that environment variables may have been
read. No value is ever printed: secrets go from a 0600 file to the CLI's
stdin, checks print names and booleans, and the files are deleted after.

1. **App secrets:** `scripts/mcp/generate_keys.py --out <0600 file>`, then
   for each name `railway variable set NAME --stdin --skip-deploys -p … -e …
   -s …`. Proof: SHA-256 fingerprints compared under `railway run` (changed /
   unchanged only) and each live value equal to the generated one.
2. **`postgres`:** Railway → Postgres → Database → Config → Connection →
   **Regenerate**, done by the owner. It changes the database password and
   `POSTGRES_PASSWORD` / `PGPASSWORD` / `DATABASE_URL` together and restarts
   Postgres. Never `ALTER USER postgres` or edit the variable by hand.
3. **`mita_mcp`** (Railway cannot regenerate a custom role): open a temporary
   TCP proxy; under `railway run --service Postgres`, `SET log_statement =
   'none'` and `ALTER ROLE mita_mcp WITH PASSWORD '<SCRAM-SHA-256 verifier
   computed locally>'`; write `postgresql://mita_mcp:…@postgres.railway.internal:5432/railway`
   to the 0600 file and set `DATABASE_URL` from it with `--stdin
   --skip-deploys`. Check that the old password is rejected and the new one
   accepted, then remove the proxy and check the endpoint no longer serves
   Postgres.
4. **Deploy** the pinned commit (connect the source again with it); the
   service reads the new values at start.

Consequences: every staging ChatGPT connection, access and refresh token from
before the rotation is invalid (reconnect); analytics pseudonyms restart.
Result 2026-10-23: 8 app secrets, `DATABASE_URL`, the `postgres` and
`mita_mcp` passwords rotated; both old passwords rejected; deployment
`33783139` verified (HANDOFF.md). Production was not touched.

## Left on staging (2026-11-02/03, MCP 2.5.0 and 2.6.0 checks) — DELETED 2026-11-04

All of the accounts below (and those of 2026-10-24) were deleted on
2026-11-04 over Railway SSH (`MCP 2.7.0` above); kept for the record.

Fictional accounts created over HTTPS, not deleted (no database access):
`bills-smoke-<8 hex>@example.com` (×2), `v2e2e_<10 hex>@example.test` (×2),
`calendar-review-<8 hex>@example.com` (×4) and `personal-<8 hex>@example.com`
(×6), with their DCR clients. Delete them
with `e2e_v2.cleanup` per account the next time a proxy is open, then the
token-less OAuth clients registered on 2026-11-02 after 22:39 UTC.

## Left on staging (2026-10-24)

The calendar review (`scripts/mcp/calendar_widget_review.py`) ran against
staging through the public endpoints only, without the database: the TCP
proxy its clean-up needs was not opened that day. Still there:

* one fictional account `calendar-review-<8 hex>@example.com` (password not
  kept; its own month: profile, four regular payments, October and November
  plans, a goal, 26 expenses — 24 in October, 2 in September);
* the DCR client registrations of that run and of the sign-in screenshot
  run (no tokens apart from the review account's).

Remove them the next time a proxy is open, with `e2e_v2.cleanup` per account
(the `users` row alone is not enough: `transactions` has no foreign key to
`users`), then delete OAuth clients that hold no tokens and were registered
on 2026-10-24.

## Database

* Migrated from the operator machine (the MCP container never migrates):
  empty → `0037` on 2026-10-03, `0037 → 0039` on 2026-10-13,
  `0039 → 0040` on 2026-10-28, `0040 → 0042` on 2026-11-04 over Railway
  SSH with a temporary key, no TCP proxy (`alembic current` = `0042 (head)`);
  `0042 → 0044` on 2026-11-04; `0044 → 0045` on 2026-11-24 over Railway SSH
  with a temporary key and `lock_timeout`, no TCP proxy (Gate 2 below);
  `0045 → 0046` on 2026-12-10 the same way; `0046 → 0047` on 2026-12-21
  (not recorded here by whom or how: "MCP 2.12.0" below).
* `mcp_oauth_authorization_codes` and `mcp_oauth_refresh_tokens` include
  `token_version` and `credential_fingerprint`.
* Seeded with `scripts/mcp/seed_staging_db.py` (canonical writers only):
  one account `staging-review@example.test`, Europe/Sofia, EUR, stated income
  4,200, profile-derived October 2026 plan (2,358.00 over 91 rows), 7 live
  expenses totalling 246.94 with merchants prefixed "Staging", one
  soft-deleted 999.99 "Staging DELETED Purchase", one goal, rent (monthly) and
  insurance (once) scheduled. Contents verified: 1 user, 7 live + 1 deleted
  transactions, 0 leftover OAuth clients.

## Re-running the checks

```bash
# from a directory linked to the staging project (railway link …)
# database access only through Railway SSH (no TCP proxy, owner brief
# 2026-11-04): ssh -N -L 15432:postgres.railway.internal:5432 \
#   mita-mcp-staging-staging.up.railway.app@ssh.railway.com   (needs a key)
railway run --service Postgres -- sh -c '…'   # build STAGING_DB_URL on 127.0.0.1:15432
PYTHONPATH=. .venv-mcp/bin/python scripts/mcp/e2e_http.py \
  --base-url https://mita-mcp-staging-staging.up.railway.app \
  --database-url "$STAGING_DB_URL" --state /tmp/e2e.json --phase first
# restart the service, then --phase after-restart
PYTHONPATH=. .venv-mcp/bin/python scripts/mcp/staging_failure_modes.py \
  --base-url https://mita-mcp-staging-staging.up.railway.app --database-url "$STAGING_DB_URL"
```

Both scripts create a temporary fake user and delete it; neither prints
tokens, codes or passwords; both refuse production hosts. v2 adds
`scripts/mcp/e2e_v2.py --base-url … [--database-url …]` (the acceptance
conversation; results in `staging-acceptance-v2.md`).

Removing a proxy (the pre-2026-11-04 practice, now ruled out): Railway's
`delete-tcp-proxy` can lose its response and still apply a little later.
Confirm with `list-tcp-proxies` (empty) and a connection attempt through the
old endpoint (no Postgres answer) — the proxy host may still accept a bare
TCP handshake on the port.

## Tearing staging down

Railway → project `mita-mcp-staging` → Settings → Danger → Delete project.
Nothing in production depends on it.
