# When a release goes wrong: how to get back

> This page is about the app's production. MITA in ChatGPT gets one of its own
> ([the plan](production-own-project.md), with its own "Ways back"). For damaged
> data the way of section 6 is the same there, with that database.

For the owner and whoever helps. Nothing here has been done in production.
Every way back below was rehearsed with fictional data, on PostgreSQL 17 and
with the three real builds ("What was rehearsed").

**Three things never to do**

1. **Never restore a backup over the live database.** Everything people wrote
   since the backup would be gone.
2. **Never `alembic downgrade`.** It deletes the tables of the release with
   what is in them: every ChatGPT connection, the budget lines people named
   themselves, payment links, feedback. `scripts/rollback/automated_rollback.py`
   does exactly that. Do not run it, nor `scripts/migration_manager.py`,
   `scripts/production_database_backup.py`, `scripts/production_backup.py`,
   `scripts/backup_database.py` or `scripts/pg_backup.sh`: they are from 2025 and
   know nothing of this release. For MITA in ChatGPT there is
   [a program of its own](backups.md).
3. **Never start the build of before on schema 0047.** It cannot.

## Where am I?

Open `https://mita-production-production.up.railway.app/health`, and Railway →
`mita-production` → Deployments.

| `/health` says | The newest deployment | You are here |
|---|---|---|
| `alembic_revision` `0036`, the old commit | failed | **1. The migration failed.** Nothing was written |
| nothing for two minutes | failed or restarting | **2. Nothing answers** |
| `0047` | the recovery build, and it misbehaves | **3. Step 1 misbehaves** |
| `0047` | the release, and it misbehaves | **4. The release misbehaves** |
| `0047`, all well | – but MITA in ChatGPT misbehaves | **5. Only ChatGPT misbehaves** |
| anything | figures are wrong, or rows are missing | **6. Data is damaged.** First pause writing |
| `database` is not `connected`, and the volume is gone | – | **7. The database is lost** |

## 1. The migration failed

The eleven migrations run in one transaction: all or nothing. The database is
at 0036 and unchanged, and the build of before goes on serving. **Nothing has
to be restored.**

1. Read the log of the failed deployment, from `Running upgrade`.
2. `lock timeout`: somebody was in the way. Run
   `scripts/release/preflight.sql`; when it says GO, press Redeploy.
3. Any other error: leave it. Turn it into a fix, rehearse the fix on the copy
   (checklist, step 9), and start again another day. Until then switch
   automatic deployment off (Settings → Source → Disable), so that a push does
   not try again by itself.

## 2. Nothing answers

This can only happen while the health check is off (checklist, step 4).

1. Find out where the database is: `SELECT version_num FROM alembic_version`.
2. `0036`: Deployments → the last one that worked (`3aa52b7` or `27ed25d`) →
   ⋮ → Redeploy.
3. `0047`: that build cannot start any more. Go to 3.

## 3. Step 1 misbehaves

The code is today's. What is new is Python 3.12 by name, the packages, and the
schema. The schema is unlikely to be the reason: today's code passes its own
test suite on it (1,310 of 1,312; the two others fail without it too). So keep
the schema and go back to the old packages:

* Settings → Source → branch `claude/recovery-schema-0047-old-packages`
  (commit `42b0ff41`): the same build before the packages were changed.
* It brings the 146 known advisories back. It is for days, not for good.

## 4. The release misbehaves

1. Deployments → **step 1's deployment** → ⋮ → **Rollback**. Nothing is built
   and nothing is migrated. Railway keeps it for 72 hours after it was replaced
   (Hobby; 120 on Pro). Later: Settings → Source → branch
   `claude/recovery-schema-0047`, and it is built again.
2. **At once:** Settings → Source → that branch, or Disable automatic
   deployment. `main` still ends with the release, and the next push would
   deploy it again.
3. Look at `/health` (step 1's commit, `0047`) and at the app.

**What people keep:** everything. Accounts, expenses, plans and goals made
under the release are there and usable, those from ChatGPT too. **What pauses:**
the rules that came with the release. While today's code runs, the app's own
API moves money between budgets by its older rules, also in a plan made in
ChatGPT. ChatGPT itself is a service of its own and goes on.

Afterwards the release can be deployed again as it is: nothing has to be
migrated and ChatGPT stays connected.

## 5. Only ChatGPT misbehaves

It is a separate service. Leave the API alone.

* A released version before this one exists: pin `mita-mcp` to its commit.
  Both work on 0047.
* This is the first one: remove the service's domain. ChatGPT then says that
  MITA cannot be reached. Nothing is lost.

## 6. Data is damaged

**First pause writing, then look.** Reading goes on. Recording an expense
ends in an error; nothing is accepted and then lost.

```sql
-- as postgres, in the production database (Railway calls it "railway")
ALTER DATABASE railway SET default_transaction_read_only = on;
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
 WHERE datname = current_database() AND pid <> pg_backend_pid();
```

The commands run on the computer that made the backup, in a window prepared as
in step 6 of the checklist.

1. **A second backup, now**, before anybody repairs anything: checklist, steps
   7 and 8, with other names (`mita_second`, `~/mita-second.dump`). It holds
   everything written since the first.
2. The first backup is still restored there as `mita_restored`. If not,
   restore it there again. Never into the live database.
3. What differs, by table and key and without a single value:

   ```bash
   export FIRST_URL=postgresql:///mita_restored SECOND_URL="$LIVE_URL"
   python scripts/release/compare_databases.py --rows rows.txt
   ```

   Each line is a table, a sign and a key. `-` is missing in the live
   database, `~` has changed, `+` is new since the backup. `+` rows are
   people's work: leave them alone. Lines of `public.alembic_version` and
   `analytics.segment_thresholds` are the release itself: leave them out too.
4. Keep only the lines of the damaged rows in a copy, `chosen.txt`. A person's
   own correction is also a `~`. Then:

   ```bash
   python scripts/release/compare_databases.py --take chosen.txt --sql repair.sql
   ```

   A person reads `repair.sql`. Then it runs, in one transaction and while
   everybody else is still paused:
   `psql "$LIVE_URL" -v ON_ERROR_STOP=1 -f repair.sql`.
5. End the pause. The `BEGIN READ WRITE` is needed: this session is paused too.

   ```sql
   BEGIN READ WRITE;
   ALTER DATABASE railway RESET default_transaction_read_only;
   COMMIT;
   -- and once more the pg_terminate_backend from above
   ```

6. Delete `rows.txt` (the script never writes over a file) and compare again
   as in 3. No chosen row is missing any more. The repaired ones are still
   listed as `~`, now only because of `updated_at`: the database writes the
   time of the repair there. Whatever else is left is people's own work. Then
   delete `rows.txt`, `chosen.txt` and `repair.sql`: the last one holds
   people's data.

## 7. The database is lost

**For MITA in ChatGPT, the project of its own:** [backups.md](backups.md), "When it is
needed". What follows here is the app's production.

Only the owner decides this: **everything after the last backup is gone.**

1. If Railway has a backup of the volume: "Restore into new service". It
   leaves the damaged one alone. Look at both before choosing.
2. Otherwise a new PostgreSQL 17 service, and the last dump into it
   (`pg_restore --exit-on-error --no-owner --no-acl`), compared with step 8's
   counts and sums.
3. Roles are not in a dump: run `scripts/mcp/mcp_service_role.sql` again.
4. Point `DATABASE_URL` of both services to it.
5. Tell people what was lost and since when.

## What was rehearsed

`scripts/release/rehearse_production.py`: 1,002 fictional accounts, 100,000
expenses, 56,000 plan rows, at least one row in every table. Three real builds,
each started by `start.sh` in production mode: what runs today (`27ed25d4`),
the recovery build (`a565eb77`) and the release; the ChatGPT service with its
own database role.

| | PostgreSQL 17.12, [GitHub Actions run 51243957841](https://github.com/teniee/mita_project/actions/runs/51243957841) | PostgreSQL 15.18, a Mac |
|---|---|---|
| Checks | **107 of 107** | **107 of 107** |
| Backup of 9 MB made, restored and compared row by row | 4.1 s | 4 to 13 s |
| Start of step 1 with the migration, to the first healthy answer | 7.0 s | 7 to 8 s |
| Back from the release to step 1 | 6.5 s | 7 to 13 s |

| What was tried | What happened |
|---|---|
| A backup while people record expenses | Identical to the moment it was taken of. A dump cut short, one cent, one missing row and one missing index are each noticed |
| The migration meets an open transaction | Gives up after 6 seconds. Still 0036, nothing left behind, today's build records the next expense |
| The migration fails in its last step; its connection is cut half-way | The same |
| Step 1 | 0036 → 0047. No row that was there changes. Every screen of the app and the website's form work |
| Today's build on 0047 | Does not start: "Can't locate revision identified by '0047'" |
| Step 2 | Healthy, no migration. The app, a sign-up in ChatGPT, a budget and an expense there |
| Restoring the first backup now | 434 rows in 23 tables would be lost or set back |
| `alembic downgrade`, on a copy | Deleted 38 rows in 14 tables |
| Back to step 1 with the release's data | No row lost; the account made in ChatGPT signs in, and its plan holds the same money to the cent |
| Forward again | ChatGPT is still connected and counts the expense recorded in between |
| Writing paused | The app and ChatGPT go on reading; an expense is refused in both, and nothing is written |
| 40 changed and 7 deleted expenses | Brought back to the cent, while everybody else is still paused. A person's correction and three newer expenses stay |

The commands themselves, of the checklist's steps 6 to 9 and 11 and of section
6 above, were run on 2026-12-23 as they stand here, on a Mac. Two things were
different: a local database with fictional people stood in for production, and
the tools were PostgreSQL 15, because 17 is not installed there.

**What this cannot show**

* Production's schema may differ from what the migrations build: one missing
  cascade is known. Step 9 of the checklist tries the migration on a copy of
  the real one.
* Production's size and traffic. The figures above are for a small database.
* The clicks in Railway. They follow its documentation of 2026-12-22.
