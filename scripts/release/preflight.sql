-- Is this the database the release was rehearsed for, and is it free right now?
-- READ ONLY. Run it minutes before the migration
-- (docs/release/production-runbook.md, step 6):
--
--   psql -U postgres -d railway -f - < scripts/release/preflight.sql
--
-- It prints GO, or STOP and exit status 3. It never prints a person's row.

\set ON_ERROR_STOP on
\pset footer off
\if :{?seconds}
\else
\set seconds 60
\endif

BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '30s';

SELECT coalesce((SELECT string_agg(version_num, ', ') FROM alembic_version), 'none')
       AS revision \gset

WITH checks (place, what, ok, seen) AS (
  SELECT 1, 'the schema is 0036', :'revision' = '0036', :'revision'
  UNION ALL
  SELECT 2, 'nothing of the release is there yet', count(*) = 0,
         coalesce(string_agg(found, ', '), 'nothing')
    FROM (
      SELECT nspname AS found FROM pg_namespace WHERE nspname = 'analytics'
      UNION ALL
      SELECT tablename FROM pg_tables
       WHERE schemaname = 'public'
         AND (tablename LIKE 'mcp\_%' OR tablename LIKE 'regional\_%' OR tablename IN
              ('analytics_identities', 'obligation_payments', 'product_feedback',
               'spending_patterns'))
      UNION ALL
      SELECT 'scheduled_expenses.' || column_name FROM information_schema.columns
       WHERE table_schema = 'public' AND table_name = 'scheduled_expenses'
         AND column_name IN ('origin', 'day_of_month', 'ends_on')
    ) AS release
  UNION ALL
  SELECT 3, 'users, transactions and scheduled_expenses have uuid keys', count(*) = 3,
         count(*) || ' of 3'
    FROM pg_index i
    JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = i.indkey[0]
   WHERE i.indisprimary AND i.indnkeyatts = 1 AND a.attname = 'id'
     AND a.atttypid = 'uuid'::regtype
     AND i.indrelid IN (to_regclass('public.users'), to_regclass('public.transactions'),
                        to_regclass('public.scheduled_expenses'))
  UNION ALL
  SELECT 4, 'this role may create tables and schemas',
         has_schema_privilege('public', 'CREATE')
           AND has_database_privilege(current_database(), 'CREATE'),
         current_user::text
  UNION ALL
  SELECT 5, 'it can be written to (no pause was left on)',
         current_setting('default_transaction_read_only') = 'off'
           AND NOT pg_is_in_recovery(),
         'default_transaction_read_only = '
           || current_setting('default_transaction_read_only')
  UNION ALL
  SELECT 6, 'no transaction is open for longer than ' || :seconds || ' s', count(*) = 0,
         count(*) || ' open'
    FROM pg_stat_activity
   WHERE datname = current_database() AND pid <> pg_backend_pid()
     AND xact_start < now() - :seconds * interval '1 second'
)
SELECT bool_and(ok) AS go,
       string_agg(CASE WHEN ok THEN 'ok    ' ELSE 'STOP  ' END || what
                    || ' (found: ' || seen || ')', E'\n' ORDER BY place) AS report
  FROM checks \gset
ROLLBACK;

\echo :report
\if :go
\echo GO
\else
DO $$ BEGIN RAISE EXCEPTION 'STOP. Do not deploy.'; END $$;
\endif
