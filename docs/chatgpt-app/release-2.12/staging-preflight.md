# MITA 2.12.0 — staging preflight (written before any access)

> **History (2026-12-22).** Staging has run 2.12.0 with 0047 since
> 2026-12-21, 19:33 UTC (`../staging.md`). Do not run this operation again:
> 0047 is applied. 2.13.0 has no migration; its deployment is a re-pin.

Owner brief 2026-12-19 (§5, §6): migration 0047 and the reviewed build ONLY
on the verified isolated staging, after local checks pass, a recoverable
backup exists and rollback has been verified; a narrowly scoped READ-ONLY
investigation of the disputed "Rent 700" record. No change to the owner's
financial records; write tests only on disposable synthetic accounts. If
identity, backup or rollback is uncertain: stop that operation, continue the
rest. Production, `main`, publication: untouched.

## Target (must all match before anything runs)

| Item | Expected |
|---|---|
| Railway project | `mita-mcp-staging` `497476f2-de93-44b7-b170-2b175c8d5621` (separate project) |
| Environment | `staging` `0f67cf7a-5ce4-472e-a842-2e5448d64c08` |
| MCP service | `mita-mcp-staging` `833466fc-f7f2-4d51-8db1-48edfbb46057`, 1 replica |
| Live build | `38a3e6f` / deployment `f3af946d` (MCP 2.11.0, component v7) |
| Database | Postgres 18.6, system identifier `7692536193956495422`, alembic `0046`, 47 tables |
| Public URL | `https://mita-mcp-staging-staging.up.railway.app` |
| TCP proxy | none on either service (never opened) |

The working directory is linked to PRODUCTION: every command names the
staging project, environment and service explicitly.

## Local gates (done before access)

| Gate | Result |
|---|---|
| Migration 0047 up → down → up on a disposable database | 49 tables at 0047, 47 at 0046 (`ends_on` and both new tables gone), 49 again |
| Rollback by re-pin: `38a3e6f`'s own tests on a 0047 schema | 139 passed (readiness, plan, bills, calendar, accounting, payments, scheduler safety, onboarding): the old build ignores the additive columns and tables |
| Full `tests_mcp` with rendered checks on the release commit | see the evidence matrix |
| CI on the release commit | see the evidence matrix |

## Access

A temporary ED25519 key generated in the scratchpad, loaded in a dedicated
agent (`~/.ssh` untouched), registered with Railway by its comment,
`mita-staging-212`; `ssh -L 127.0.0.1:15432:localhost:5432` through the
staging Postgres container. Database credentials are read inside a
`railway run` scoped to staging and passed on stdin or in 0600 files, never
printed. Revoked and deleted at the end (`railway ssh keys list` → none).

## Order

1. **Identity**: project / environment / service ids, live deployment and
   commit, Postgres system identifier, alembic version, table count.
2. **Owner's account fingerprint (before)**: `staging_account_fingerprint.py`
   — counts and digests only; the account found by its stated facts, its
   address only in a 0600 file.
3. **Rent 700 — read-only** (`SET default_transaction_read_only = on`): the
   accounts with a saved payment of 700.00 named like rent; per row: owner
   account (by md5 of the address computed locally, never printed), origin,
   created_at, recurrence, day, status; the idempotency records that name it
   (operation, created_at — never keys or payloads); the account's creation
   time and how it signed up (OAuth clients and grants by time, no tokens);
   the e2e/acceptance accounts that existed then; whether the row's user id
   ever changed (no UPDATE path exists for `user_id`); analytics events only
   if the account consented (allow-listed fields). Report: proven / likely /
   unknown, with the evidence. Nothing is written.
4. **Backup**: `pg_dump -Fc` onto the Postgres volume
   (`mita-backups/pre-212-0047-<date>.dump`, 0600), restore-tested into a
   scratch database (row counts of every table and money sums identical),
   scratch database dropped.
5. **Rollback rehearsal on the restore copy**: `alembic upgrade 0047`, then
   `downgrade 0046`, counts identical; dropped.
6. **Migration**: `alembic upgrade 0047` as the owner role,
   `lock_timeout = 5000`; post-check: alembic 0047, new columns NULL
   everywhere, two empty tables, every other count and money sum identical.
7. **Grants**: the 0047 lines of `scripts/mcp/mcp_service_role.sql`
   (column UPDATE on `scheduled_expenses`, the two tables) — verified by
   `has_table_privilege` / `has_column_privilege` for `mita_mcp`.
8. **Deploy**: connect the service source to the release commit; the
   deployment SUCCESS; `/health` ok with the build fingerprint equal to the
   commit's (commit, schema 0047, component v8 URI and SHA-256, tools count
   and SHA-256, instructions SHA-256).
9. **Checks over public HTTPS, synthetic accounts only**: `initialize`
   serverInfo 2.12.0, `tools/list` (the four new tools), `resources/list`
   (v8), `e2e_v2.py`, `e2e_http.py` (both phases), `staging_failure_modes.py`,
   the four new tools on a synthetic account (review → apply → undo; periods
   accept / change / reject / reset; spending now), reconnect; logs scanned
   for errors and leaks; synthetic accounts deleted.
10. **Owner's account fingerprint (after)**: identical (only the schema
    changed).
11. **Revocation**: tunnel closed, key removed from Railway, agent stopped,
    key and helper files deleted.

## Rollback

* Code: re-pin `38a3e6f` (verified on a 0047 schema, above). 0047 stays: its
  columns and tables are ignored by that build.
* Schema (only if needed and only after the code rollback): `alembic
  downgrade 0046` — destructive for the reviews, the window decisions, the
  US state and gross income and any `ends_on`; restore from the backup
  instead when data must come back.

## Stop conditions

Any identity mismatch; a backup that does not restore identically; a
migration error; `/health` not ok with the right fingerprint; any change to
the owner's fingerprint. On a stop: no further writes, re-pin if deployed,
report.
