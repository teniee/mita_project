-- After migration 0045: what it did to scheduled_expenses, READ ONLY.
-- Compare with scheduled_expenses_0045_dry_run.sql run just before it: the
-- digests and the sums by status must be equal (release 2.11.0, Gate 2).
--
--   psql -U postgres -d railway -q -f - < scheduled_expenses_0045_post_check.sql

\set ON_ERROR_STOP on
\pset tuples_only on
\pset format unaligned

BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '30s';

SELECT 'alembic=' || (SELECT max(version_num) FROM alembic_version);
SELECT 'columns: ' || string_agg(column_name || ' ' || data_type || ' nullable=' || is_nullable
                                 || ' default=' || coalesce(column_default, 'none'), '; ' ORDER BY column_name)
  FROM information_schema.columns
 WHERE table_schema = 'public' AND table_name = 'scheduled_expenses'
   AND column_name IN ('origin', 'day_of_month');
SELECT 'checks: ' || string_agg(conname || ' ' || pg_get_constraintdef(oid), '; ' ORDER BY conname)
  FROM pg_constraint
 WHERE conrelid = 'public.scheduled_expenses'::regclass
   AND conname IN ('ck_scheduled_expenses_origin', 'ck_scheduled_expenses_day_of_month');
SELECT 'origin: ' || string_agg(origin || '=' || n, ' ' ORDER BY origin)
  FROM (SELECT origin, count(*) n FROM scheduled_expenses GROUP BY 1) t;
SELECT 'day_of_month: null=' || count(*) FILTER (WHERE day_of_month IS NULL)
       || ' set=' || count(*) FILTER (WHERE day_of_month IS NOT NULL)
  FROM scheduled_expenses;
SELECT 'mita_mcp may read and insert the new columns: '
       || coalesce((SELECT bool_and(has_column_privilege('mita_mcp', 'public.scheduled_expenses', c, p))::text
                      FROM unnest(ARRAY['origin', 'day_of_month']) c,
                           unnest(ARRAY['SELECT', 'INSERT']) p
                     WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mita_mcp')),
                   'no mita_mcp role');
SELECT 'sums by status: ' || string_agg(status || ' n=' || n || ' sum=' || s, ' ' ORDER BY status)
  FROM (SELECT status, count(*) n, sum(amount) s FROM scheduled_expenses GROUP BY 1) t;
SELECT 'digest(id, actual origin)=' || md5(coalesce(string_agg(id::text || ':' || origin, ',' ORDER BY id), ''))
  FROM scheduled_expenses;

ROLLBACK;
