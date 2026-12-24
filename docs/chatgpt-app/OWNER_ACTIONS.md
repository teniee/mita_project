# Owner-only actions

> **Begin with [`../release/README.md`](../release/README.md)** (2026-12-23):
> what is open, in which order, and what stops a step. This file keeps
> click-paths behind it. The staging tables below are history.
> Since 2026-12-23 the domain's DNS is in Cloudflare and the website goes to
> Cloudflare Pages; only the mail is at IONOS. For O-7 and O-8a see steps 23
> and 25–27 of [the checklist](../release/production-runbook.md).

Everything here needs your accounts, credentials, DNS, money, legal judgement
or production access. Ordered by the 13 steps of
`production-readiness.md` (why this order, and what was prepared for each
step). The O-numbers are stable; other documents refer to them.

**Production rule:** nothing in production has been changed. Steps that
deploy, restart or reconfigure production run only when you decide to run
them. Never paste a secret value into chat, an issue or git.

## Staging

v1 (8 read-only tools) — complete:

| Item | Status |
|---|---|
| S-1 staging test password | DONE (owner) |
| S-2 ChatGPT developer mode | DONE (owner) |
| S-3 staging app added; OAuth/DCR connected; consent completed | DONE — CHATGPT VERIFIED |
| S-4 acceptance prompts (positive, negative, control read) | DONE — CHATGPT VERIFIED; results in staging-acceptance.md §5 |
| S-5 *(optional)* re-check the `fcd7ae3` metadata | SUPERSEDED by S-7 (v2 replaces that build) |

v2 (free v1 read/write, 22 tools) — public automated acceptance and the real
ChatGPT results are in `staging-acceptance-v2.md` (§2–§5, §8):

| Item | Status |
|---|---|
| S-6 reconnect MITA staging in ChatGPT developer mode | DONE — CHATGPT VERIFIED (2026-10-18): plugin object recreated with DCR, all five scopes discovered, writes work |
| S-7 real-ChatGPT acceptance v2 | DONE — CHATGPT VERIFIED (§8); the cases it left open were completed in S-8 |
| S-8 final real-ChatGPT smoke test of MCP 2.1.0 | DONE — CHATGPT VERIFIED / STAGING VERIFIED (2026-10-19, `staging-acceptance-v2.md` §11): B, C, D, E, H, I, J, two real receipts and a repeated receipt with no duplicate; the opt-out verified in the database. **Staging acceptance is closed.** The synthetic `test-receipt.png` was not owner-run (repository coverage only). The ChatGPT app object's own Description field is owner-managed and moves to the listing/onboarding phase |

MCP 2.2.0 (24 tools, the financial calendar component, sign-in page v4):

| Item | Status |
|---|---|
| S-9 refresh the MITA staging app in ChatGPT developer mode (the tool list gains `get_calendar_month` and `show_financial_calendar`; no new scope, no reconnect needed unless ChatGPT asks) | OWNER REQUIRED — `calendar-owner-test.md` step A |
| S-10 review the sign-in page v4 and the calendar in real ChatGPT (phone and desktop; fullscreen; Save as PNG) | SUPERSEDED by S-11/S-12 (staging still runs 2.2.0) |

MCP 2.3.0 (R3, the final connect page, the 2026-10-27 compliance fixes):

| Item | Status |
|---|---|
| S-11 approve the 2.3.0 changes for commit, push and staging; then Claude sets `MCP_WIDGET_DOMAIN` on staging and re-pins the source (`openai-compliance-2026-10-27.md` → "Staging deployment plan") | DONE (2026-10-28: `2817bb6`, deployment `724189ec`) |
| S-12 real-ChatGPT acceptance on the phone and the computer | PAUSED at onboarding by F-11 (2026-10-28); resumes on 2.4.0 |

MCP 2.4.0 (F-11: the user's own budget lines, `user-budget-lines.md`):

| Item | Status |
|---|---|
| S-13 review F-11 and approve commit, push and staging | OWNER DECISION — next action |
| S-14 staging: `0040` from the operator machine, the `mcp_budget_lines` grant, re-pin (`staging.md`) | Claude, after S-13 |
| S-15 real-ChatGPT acceptance incl. steps 20–25 | OWNER REQUIRED — `calendar-owner-test.md`, after S-14 |

Staging acceptance (v2) is closed; production is untouched. Keep staging
running until production is live; teardown is in staging.md.

## Added by the behavioral budget (2026-11-03, MCP 2.7.0, `behavioral-budget.md`)

1. **Review the money-model change** — DONE: architecture approved in your
   brief of 2026-11-04 (only linked payments settle a bill; planned
   purchases on real dates; flexible budgets as envelopes with daily
   guidance; R2 for lines laid out by the new engine; `not_applicable` MITA
   lines with the freed money shown; proposed dates for "about once a
   week"). ChatGPT MCP App only; Flutter is legacy.
2. **Secure database path — DONE 2026-11-04** (owner authorised a temporary
   SSH key `mita-staging-270`; used, then revoked and deleted). Staging runs
   2.7.0 `2ab2e0f` (deployment `390805cb`, alembic 0042): `staging.md` →
   "MCP 2.7.0". The original wording follows for the record.
   **Decide the secure database path for staging** (BLOCKING, 2026-11-04).
   The migrations run online as the table owner; a TCP proxy is ruled out by
   your brief; Railway's private path is SSH via `ssh.railway.com`, which
   needs an SSH key on your Railway account — none is registered. Either
   register a key yourself and run `staging.md` → "MCP 2.7.0" steps 0–8, or
   authorize the operator to create a dedicated key `mita-staging-2.7.0`
   (you remove it afterwards at railway.com/account/ssh-keys; removal asks
   for your 2FA). Account keys reach every service you can, production
   included.
3. **DONE 2026-11-04** (a logical dump on the volume instead of a Railway
   volume backup, which needs a Pro workspace). **Then, in that order**:
   Railway volume backup, migrations 0041 + 0042,
   the two grants in `scripts/mcp/mcp_service_role.sql`, verification, pin
   staging to the 2.7.0 commit, public checks with fictional accounts, your
   account's fingerprint unchanged (`scripts/mcp/staging_account_fingerprint.py`).
4. **Your acceptance in real ChatGPT, phone first:**
   `acceptance-2.7.0-chatgpt.md` (A–D on a new fictional account; E is your
   own November — preview only, saved only if you say "save"; the €60 car
   part and the €23.50 cosmetics stay ordinary spending unless you say they
   paid a loan).
5. **Production** only after that: the same migrations (applied by
   `mita-production`'s `start.sh` on merge) and grants.

## Added by the 2026-10-27 compliance audit (`openai-compliance-2026-10-27.md`)

**O-12b Data residency of the OpenAI project.** "Projects with EU data
residency cannot submit plugins with MCP servers." Submit from a project with
global data residency (create one in the same organization if needed).

**O-19 Usage policies — DONE (owner, 2026-10-28).** The owner verified the
official page (https://openai.com/policies/usage-policies/): update dated
2026-10-21, effective 2026-11-20, the previous policy in effect until then;
new rules relevant to MITA: no tools giving tailored advice that requires a
professional licence without a licensed professional, no automation of
high-stakes actions in financial activities, credit or insurance without
human review, stronger protections for children and teens. Result: PASS for
MITA's current scope (`openai-compliance-2026-10-27.md` → A5). Re-check before
adding any investment, credit, insurance, tax or legal guidance or any
automated action on money. The age decision stays O-9c.

**O-20 Countries — DONE** (owner, 2026-12-19): the United States only
(`publication.countries: ["US"]`).

**O-17 additions.** (d) A ChatGPT-created account can only be deleted in the
MITA app, which is not released: until it is, the privacy policy and the
support page offer deletion on request (both texts are written, 2026-12-22),
and whoever answers the mailbox runs `scripts/mcp/delete_account.py`
(`legal/support-page.md`, last section). (e) Without
consent MITA still counts tool calls linked to nobody: disclose that in the
policy, or tell Claude to turn it off (one line in `analytics.py`).

**O-21 Listing icons — DONE** (2.13.0, 2026-12-22): all four are drawn from
the Figma master.

## Step 1 — Rotate historically exposed credentials (O-1 … O-4)

**Moved on 2026-12-22 to `../release/credential-rotation-checklist.md`**, which
is complete: it covers every secret of production (Railway's incident of
2026-10-21 included), the services of earlier years and the proof at the end.

Two things this step used to say were wrong. The key that signs the app's
tokens is `SECRET_KEY`, not `JWT_SECRET`. And the script knew 33 of the public
values; it knows 43 now, so an earlier "0 matches" proves nothing.

**O-4b, the public access to the production database:** removed. Verified by
reading on 2026-11-17. Never add one again.

## Step 2 — Domain

**O-5 Choose the public domain.** `mita.finance` is not registered.
Recommended: `mitafinance.com` (owned, IONOS) with `mitafinance.com` + `www`
for the website, `mcp.mitafinance.com` for the MCP service and a support
mailbox on the same domain (IONOS mail or another provider). Check: a test
e-mail to the support address arrives.

## Step 3 — HTTPS website

**O-8a Fix TLS.** Today the apex fails the TLS handshake and `www` has no
DNS record. IONOS → Domains & SSL → `mitafinance.com` → assign an SSL
certificate covering the apex and `www`; add a `www` record (CNAME to the
apex or the hosting target). Or move the single-page site (branch
`website`) to a host with automatic TLS. Check:
`curl -sSI https://mitafinance.com/` → 200 with a valid certificate and
`curl -sSI https://www.mitafinance.com/` → 200 or 301 to the apex.

## Step 4 — Privacy Policy, Terms, Support pages

**O-9, O-8b, O-17: written on 2026-12-22**, as drafts for a lawyer: `/privacy`,
`/terms` and `/support` on the branch `website-launch-pages` (draft PR #291,
nothing published). What is missing is asked once, in
`../release/owner-questionnaire.md`; how long each kind of data is kept, in
`../release/data-retention.md`. `legal/policy-redline.md` was the preparation
and stays for its reasons.

Usage statistics rest on consent: the box on the sign-in page starts unticked
(your decision of 2026-10-25; a pre-ticked box is not valid consent under the
GDPR, CJEU C-673/17 *Planet49*), and turning them off in ChatGPT deletes the
linked events. Without consent MITA counts tool calls linked to nobody; the
draft says so.

## Step 5 — Age requirement

**O-9c Decided on 2026-12-24:** from 13, or the higher minimum age of a country;
under 18 with a parent's or guardian's permission. A lawyer's look and the page
for a new account are left: `../release/age-13-plus.md`. Nothing in the app
enforces an age today.

## Step 6 — Production MCP service (after Step 7)

**O-6 Create `mita-mcp`.**
1. Locally: `python scripts/mcp/generate_keys.py` — paste each line into the
   service's variables. Never commit it.
2. Railway → project **Mita Finance** → environment **production** → New →
   GitHub repo `teniee/mita_project`, **pinned to the released commit**, never
   following a branch → name `mita-mcp`.
3. Settings, mirroring staging: builder Dockerfile, path
   `deploy/mcp/Dockerfile`; healthcheck `/health`, timeout 60; restart on
   failure, 5 retries; **1 replica** (rate limits are per replica); region
   us-east4 (same as the API and the database); public networking through
   the generated/custom HTTP domain only, **no TCP proxy** (per-IP limits
   trust the `X-Real-IP` Railway's HTTP edge writes; the service refuses to
   start while it has a TCP proxy).
4. Variables: `ENVIRONMENT=production`, `MCP_PUBLIC_URL=https://mcp.mitafinance.com`,
   `MCP_AUTH_MODE=builtin`, `MCP_SUPPORT_URL=https://mitafinance.com/support`,
   `LOG_LEVEL=INFO`, `PORT=8080`, the
   `generate_keys.py` values (`MCP_OAUTH_PRIVATE_KEY`, `MCP_LOGIN_CSRF_SECRET`,
   `MCP_GRANT_FINGERPRINT_SECRET`, `MCP_DATA_SECRET`, `MCP_ANALYTICS_SECRET`,
   `MCP_METRICS_TOKEN`, and new `JWT_SECRET`/`SECRET_KEY` that are never the
   API's). Never reuse a staging value. `MCP_ANALYTICS_SECRET` must then stay
   unchanged (rotating it splits every user's usage history).
   `MCP_WIDGET_DOMAIN`: the dedicated origin OpenAI requires for an app
   with UI (`_meta.ui.domain` on the calendar component; unique to MITA —
   e.g. `https://mcp.mitafinance.com`). The service refuses to start in
   production without it (since 2026-10-27).
   Source: after publication OpenAI's directory talks to this service
   directly and every deploy is live at once (tool metadata changes wait for
   OpenAI's automated checks). That is why it is pinned to reviewed commits.
   `DATABASE_URL`: use the least-privilege role — after Step 7, run
   `scripts/mcp/mcp_service_role.sql` as the database owner in
   `mita-production-db` (not Supabase; command in deployment.md) and build
   the URL with user `mita_mcp` on the private host, the way
   `mita-production`'s is built (`mita-production-db` has no `DATABASE_URL`
   variable). Do not set `OPENAI_API_KEY`, SMTP or IAP variables.
5. Deploy. Check: deploy log shows Uvicorn on 8080; `/health` → 200.

**O-7 DNS.** `mita-mcp` → Settings → Networking → Custom domain
`mcp.mitafinance.com` (port 8080) → add the CNAME (and TXT, if Railway asks)
in Cloudflare, "DNS only". Check:
```bash
H=https://mcp.mitafinance.com
curl -s $H/health                                    # {"status":"ok",...}
curl -s $H/.well-known/oauth-protected-resource/mcp  # resource = $H/mcp
curl -s -o /dev/null -w '%{http_code}\n' -X POST $H/mcp \
  -H 'content-type: application/json' -H 'accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'  # 401
```

## Step 7 — Migrations 0037–0047 (merge)

**O-11: `../release/production-runbook.md`, parts A to D**, and
`../release/recovery.md` for what to do when something goes wrong. The steps
that stood here (one merge, 0037–0039, `alembic downgrade` as the way back) are
in this file's history and must not be followed: today's build cannot start on
the new schema, and a downgrade deletes every ChatGPT connection, profile,
budget line, payment link, feedback and usage event.

## Step 8 — Production review account

**O-10 Create it** exactly as in `review/review-account.md`, which gives every
sentence to say and every figure to expect. A mailbox on the domain from
Step 2, a MITA account with e-mail and password (not Google sign-in), no
Premium, no MFA. Five wrong passwords lock it for 30 minutes.

## Step 9 — OpenAI verification (start now)

**O-12** platform.openai.com → Settings → Organization → Verification
(individual, or business "YAKOVLEV LTD"). The submitter needs Owner or Apps
Management Write.

## Steps 10 to 13 — Domain check, video, package, submission

**O-13, O-14, O-15: `../release/openai-submission.md`**, from the top. The video
follows `review/demo-script.md`.

## Optional

**O-16 Google-only accounts.** They have no MITA password and cannot connect.
Decide whether to add "Sign in with Google" to the consent page (needs a
Google OAuth web client) or a "set password" flow in the app.

**O-18 Metabase (when you want dashboards).** `product-analytics.md` lists the
questions and the views behind them; until then
`scripts/mcp/analytics_report.py` prints the same report. Hosting Metabase is
a billing decision (Metabase Cloud, or a Railway service in the production
project). Connect it ONLY with `mita_analytics_reader`
(`scripts/mcp/analytics_reader_role.sql`), never the owner or `mita_mcp`
role, and do not expose it publicly without its own sign-in.
