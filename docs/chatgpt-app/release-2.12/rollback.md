# MITA 2.12.0 — rollback (staging; production is untouched)

> **From 2.13.1 back to 2.13.0 (since 2026-12-22):** re-pin
> `374da23aa745df435c4a4422a5abb23f926fbc6b`. The schema is the same, 0047,
> and 2.13.1 stores nothing new: no database step. One option goes away
> (`forget_us_state`), so refresh the connector. The calendar's address stays
> `…-v9.html`.
>
> **From 2.13.0 back to 2.12.0 (since 2026-12-22):** re-pin
> `e17c252d949e91d646e8c62d935b3c81a550b32e`. The schema is the same, 0047:
> no database step, never a downgrade. After it `/health` says 2.12.0 and the
> calendar's address is `…-v8.html` again, so refresh the connector
> (Settings → Apps → MITA → Refresh). 2.13's two marks in
> `daily_plan.plan_json` (the day a schedule began, "only this month") are
> ignored by 2.12.0: a line kept for one month only then continues in the
> next month's plan, as it did before.
>
> Rehearsed on 2026-12-22 on local servers with one database and a fictional
> account: a month saved by 2.13.0 with both marks was read by 2.12.0 with
> the same money on every line, an expense was recorded and deleted there,
> and 2.13.0 then read the same figures again (62 checks).
>
> The rest of this file is the way back from 2.12.0 to 2.11.0.

Staging: project `mita-mcp-staging` (`497476f2-…`), environment `staging`
(`0f67cf7a-…`), service `mita-mcp-staging` (`833466fc-…`). The working
directory is linked to PRODUCTION: always name the staging project,
environment and service.

## 1. Code (first, always enough on its own)

Re-pin the service to 2.11.0's build `38a3e6f`
(`38a3e6f5bb389571d14b976db8a054ba395c81c6`): Railway → mita-mcp-staging →
Settings → Source → commit, or `connect-service-source` with that
`commitSha`. Not "Redeploy" (it rebuilds the current commit). Then:

* `/health` → `ok`, version `2.11.0`;
* `resources/read ui://mita/financial-calendar-v7.html` = that commit's
  component.

0047 stays applied: 2.11.0 ignores its columns and tables — verified before
the release by running 38a3e6f's own tests on a 0047 schema (readiness,
plan, bills, calendar, accounting, payments, scheduler safety, onboarding:
139 passed).

What the user then loses until 2.12 returns: the periods and today's answer,
the review of saved payments, the US state and gross income in the profile.
What stays true: a payment stopped from a date (`ends_on`) is IGNORED by
2.11.0 — its later due dates come back and are held again. Before a code
rollback with any `ends_on` set, list those rows read-only and tell the
users concerned.

## 2. Schema (only after the code rollback, only if needed)

`alembic downgrade 0046` as the owner role through the SSH tunnel, with
`lock_timeout`. **Destructive** for what 0047 added: the reviews of saved
payments (`mcp_obligation_reviews` — including the ones that could undo a
correction), the decisions on periods (`mcp_window_decisions`), the US state
and gross household income, every `ends_on`. A corrected row keeps its
corrected values. Rehearsed on the restored copy of the pre-release backup
(see the staging record) before the migration ran.

## 3. Data (only if data must come back)

Restore the pre-release dump (`/var/lib/postgresql/data/mita-backups/
pre-212-0047-<date>.dump` on the staging Postgres volume, SHA-256 in the
staging record) into a scratch database first, compare, then decide with the
owner: a restore replaces everything written after the dump, the owner's own
use of ChatGPT included.

## 4. ChatGPT side

A connector that has the 2.12 tool definitions keeps asking for
`…-v8.html`; after a code rollback that URI no longer exists on the server:
refresh the connector (Settings → Apps → MITA → Refresh) so it reads 2.11.0's
tools. (2.12 itself serves v7 and v5 for hosts that have not refreshed.)
