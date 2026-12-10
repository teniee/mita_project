# Staging preflight — MITA 2.11.0 final release sprint (migration 0046)

Owner brief of 2026-12-09 ("FINAL RELEASE SPRINT"): *"I authorize a
STAGING-ONLY deployment and required additive migration after successful
tests, a verified backup and restore, and a documented preflight. Do not
access or modify production data. Do not run destructive migrations. Stop for
owner approval if any unexpected database risk or destructive operation is
required."* This document is that preflight, written before any staging
access. Results are recorded in `staging.md` → "MCP 2.11.0 final".

## Verified read-only before access (2026-12-09)

| Item | State |
|---|---|
| Project / environment | `mita-mcp-staging` (`497476f2-de93-44b7-b170-2b175c8d5621`) / `staging` (`0f67cf7a-5ce4-472e-a842-2e5448d64c08`): services `mita-mcp-staging` (`833466fc-…`) and `Postgres` (`0d97d1f6-…`) only |
| Live code | `ae95f9cae7566508ba6322f369b957de78a6c586`, deployment `f579a497-a561-4b40-a7e1-e50370f39dc1` SUCCESS (2026-11-30 18:46 UTC); no staged changes |
| Public | `/health` → `{"status":"ok","service":"mita-mcp","version":"2.11.0"}`; **no TCP proxy** on either service |
| SSH keys | none registered (`railway ssh keys list`) |
| Expected database | PostgreSQL 18.6, system identifier `7692536193956495422`, alembic `0045` (to be confirmed over SSH before anything is written) |
| This working directory | linked to **production** (`Mita Finance`): every Railway command names the staging project, environment and service explicitly |

## What changes on staging

1. **Migration 0046** (`alembic/versions/0046_household_children.py`):
   `mcp_user_profiles.children_under_14 SMALLINT NULL` and one CHECK
   (`children_under_14 IS NULL OR (household_size IS NOT NULL AND 0 ≤ … ≤
   household_size − 1)`). Additive: `ADD COLUMN` of a nullable column is
   metadata-only; the CHECK scans the table once and every existing row is
   NULL, so it holds. No row changes. The MCP role's table-level grant
   covers the column (no grant change). Run with `lock_timeout = 5s`.
2. **Regional data**: one ingestion run of Eurostat (`--provider eurostat`,
   in-region, inside the MCP container, as `mita_regional_ingest` with a
   temporary LOGIN password set from a locally computed SCRAM verifier, then
   NOLOGIN again): new datasets `ilc_di01`, `hbs_str_t223`, `hbs_exp_t133`
   and the HICP codes CP00 / CP111; existing rows upserted unchanged
   (idempotent, run twice). No schema change.
3. **Code**: re-pin `mita-mcp-staging` to the CI-green commit of this sprint
   (`connect-service-source` with `commitSha`). `/health` stays 503 until
   0046's column is visible to `mita_mcp` (`REQUIRED_COLUMNS`), so the
   migration goes first.

## Order and stop conditions

1. All local suites and GitHub CI green on the pushed commit — **else stop**.
2. Temporary ED25519 key `mita-staging-2110c` in a dedicated agent in a
   scratch directory (`~/.ssh` untouched), registered by its agent comment;
   tunnel bound to 127.0.0.1 through the staging Postgres container.
3. Identify the target read-only: system identifier, alembic `0045`, table
   and row counts; **stop if any differs from the expected database**.
4. Owner's account fingerprint before (`staging_account_fingerprint.py`,
   counts and digests only; the account found by stated facts, the address
   never printed).
5. **Backup**: `pg_dump -Fc` onto the Postgres volume
   (`/var/lib/postgresql/data/mita-backups/pre-2110-0046-<date>.dump`, 0600),
   sha256 recorded. **Restore test** into a temporary database: no errors,
   identical row counts in every table, money sums identical (expenses,
   plan, saved payments); temporary database dropped. **Stop if the restore
   differs.**
6. `alembic upgrade 0046` (owner role, `lock_timeout=5000`); post-check:
   alembic `0046`, the column and CHECK present, row counts and money sums
   identical to step 5. **Stop and restore if not.**
7. Re-pin to the sprint's commit; wait for SUCCESS and `/health` 200 with
   0046 visible. Rollback: re-pin `ae95f9c` (it ignores the column).
8. Ingestion (run 1, then run 2 = unchanged); provenance checks (no row
   without an https source, no amount without a currency, no Eurostat row
   outside its licence).
9. Checks over public HTTPS with fictional accounts (≤ 5 sign-ups an hour
   per IP): `e2e_v2.py`, `smoke_envelopes_2100.py`, the owner's acceptance
   script rehearsed (`acceptance-final-2.11.0.md`, F-2 and the rhythm
   examples), `calendar_widget_review.py --axe` against staging; logs
   scanned for errors and leaks.
10. Clean-up of fictional accounts with `e2e_v2.cleanup`; owner's account
    fingerprint after = before (but for 0046's NULL column).
11. Revoke: tunnel closed, key removed (`railway ssh keys list` empty), agent
    stopped, local key, config, known_hosts and state files deleted.

Never: a TCP proxy, `alembic downgrade`, a blind `UPDATE`, production,
`main`, a merge of PR #288.

## Rollback

* Code: re-pin `ae95f9c` (2.11.0 before this sprint).
* Data: 0046 adds a nullable column only; nothing to roll back for code
  that ignores it. `alembic downgrade 0045` drops the column and any
  children counts entered since — destructive, so it needs the owner's
  approval; the restore-tested dump is the fallback.
* Regional rows are additive and keyed; the older code ignores the new
  indicators.
