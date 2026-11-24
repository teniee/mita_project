-- Dry run of migration 0045 on scheduled_expenses: which saved payments 0045
-- marks 'chatgpt', which stay 'unknown', and why. READ ONLY: one transaction
-- that is rolled back and creates nothing. Release 2.11.0, Gate 2
-- (docs/chatgpt-app/scheduled-obligations-safety.md, "Migration 0045").
--
--   psql -U postgres -d railway -q -v per_row=1 -f - < scheduled_expenses_0045_dry_run.sql
--
-- * Refuses (prints one line) unless alembic is at 0044 and
--   scheduled_expenses has no origin / day_of_month column yet.
-- * Never prints an e-mail, a merchant, a description or a name. A user is a
--   short label (the first 8 hex of md5(user id)) and an account class.
-- * per_row=0 prints only the totals (use it on production: no row of a real
--   user is listed).
-- * The prediction is the migration's own join, verbatim
--   (alembic/versions/0045_scheduled_expense_origin_day.py): a row becomes
--   'chatgpt' only when an add_recurring_expense idempotency record of the
--   SAME user names its id in a JSON array; everything else stays 'unknown';
--   nothing becomes 'app'.
-- * The last line is a digest of (row id, predicted origin) over every row;
--   scheduled_expenses_0045_post_check.sql computes the same digest from the
--   actual origins after the migration, and the two must be equal.

\set ON_ERROR_STOP on
\pset tuples_only on
\pset format unaligned
\if :{?per_row}
\else
\set per_row 1
\endif

BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '30s';

SELECT (SELECT max(version_num) FROM alembic_version) = '0044'
   AND NOT EXISTS (
       SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'scheduled_expenses'
          AND column_name IN ('origin', 'day_of_month'))
   AS ready \gset

\if :ready

WITH acct AS (
    SELECT u.id AS user_id,
           left(md5(u.id::text), 8) AS label,
           CASE
             WHEN u.email = 'staging-review@example.test' THEN 'seeded_review'
             WHEN u.email ~* '@example\.(test|com|org|net)$' THEN
               CASE WHEN u.email ~* '^(cal210-|calendar-review-|v2e2e_|ab270-|rg290-|ob280-|env290-|e2e_|fail_|bills-smoke-|personal-|rel211-|g211-)'
                    THEN 'fictional_check' ELSE 'example_other' END
             WHEN u.monthly_income = 2000
              AND (SELECT array_agg(DISTINCT s.amount) FROM scheduled_expenses s WHERE s.user_id = u.id)
                  @> ARRAY[30, 70, 270]::numeric[]
               THEN 'owner'
             ELSE 'real_other'
           END AS class
      FROM users u
),
-- The migration's join, verbatim (its UPDATE turned into a SELECT).
made AS (
    SELECT k.user_id, ids.value AS expense_id
      FROM mcp_idempotency_keys AS k
      CROSS JOIN LATERAL jsonb_array_elements_text(
          CASE WHEN jsonb_typeof(k.resource_ids) = 'array' THEN k.resource_ids
               ELSE '[]'::jsonb END) AS ids
     WHERE k.operation = 'add_recurring_expense'
),
-- Any record of any operation or user that names an id (reason codes only).
named AS (
    SELECT k.user_id, k.operation, ids.value AS expense_id
      FROM mcp_idempotency_keys AS k
      CROSS JOIN LATERAL jsonb_array_elements_text(
          CASE WHEN jsonb_typeof(k.resource_ids) = 'array' THEN k.resource_ids
               ELSE '[]'::jsonb END) AS ids
),
r AS (
    SELECT se.id,
           left(se.id::text, 8) AS short_id,
           coalesce(a.label, '-') AS label, coalesce(a.class, 'no_user_row') AS class,
           se.category, se.amount, coalesce(se.recurrence, 'none') AS recurrence,
           se.status, se.scheduled_date,
           (se.deleted_at IS NOT NULL) AS deleted,
           se.created_at,
           CASE WHEN EXISTS (SELECT 1 FROM made m
                              WHERE se.id::text = m.expense_id AND se.user_id = m.user_id)
                THEN 'chatgpt' ELSE 'unknown' END AS predicted,
           CASE
             WHEN EXISTS (SELECT 1 FROM made m
                           WHERE se.id::text = m.expense_id AND se.user_id = m.user_id)
               THEN 'chatgpt_record_same_user'
             WHEN EXISTS (SELECT 1 FROM made m WHERE se.id::text = m.expense_id)
               THEN 'named_only_by_another_user'
             WHEN EXISTS (SELECT 1 FROM named n WHERE se.id::text = n.expense_id)
               THEN 'named_only_by_another_operation'
             WHEN EXISTS (SELECT 1 FROM mcp_idempotency_keys k
                           WHERE k.user_id = se.user_id AND k.operation = 'add_recurring_expense')
               THEN 'no_record_user_has_other_chatgpt_saves'
             ELSE 'no_chatgpt_record'
           END AS reason,
           (se.status = 'pending' AND se.deleted_at IS NULL) AS live,
           -- monthly_obligations.due_dates_in_month for a non-app row (0045
           -- keeps that rule for 'chatgpt' and 'unknown' alike): a repeating
           -- payment counts once it runs (its date before the first of the
           -- month after next); a one-time payment only in its own month.
           CASE WHEN se.status <> 'pending' OR se.deleted_at IS NOT NULL THEN false
                WHEN se.recurrence IN ('monthly', 'weekly') THEN se.scheduled_date < DATE '2027-01-01'
                ELSE se.scheduled_date >= DATE '2026-11-01' AND se.scheduled_date < DATE '2026-12-01'
           END AS counts_2026_11,
           CASE WHEN se.status <> 'pending' OR se.deleted_at IS NOT NULL THEN false
                WHEN se.recurrence IN ('monthly', 'weekly') THEN se.scheduled_date < DATE '2027-02-01'
                ELSE se.scheduled_date >= DATE '2026-12-01' AND se.scheduled_date < DATE '2027-01-01'
           END AS counts_2026_12,
           (se.recurrence = 'monthly'
            AND se.scheduled_date = (date_trunc('month', se.scheduled_date) + interval '1 month - 1 day')::date
            AND extract(day FROM se.scheduled_date) < 31) AS possibly_clamped
      FROM scheduled_expenses se
      LEFT JOIN acct a ON a.user_id = se.user_id
),
lines AS (
    SELECT 1 AS k, 0::bigint AS n,
           'target: alembic=' || (SELECT max(version_num) FROM alembic_version)
           || ' rows=' || count(*) || ' live=' || count(*) FILTER (WHERE live)
           || ' users with rows=' || count(DISTINCT label) AS line
      FROM r
    UNION ALL
    SELECT 2, 0, 'owner accounts matched=' || count(*) FROM acct WHERE class = 'owner'
    UNION ALL
    SELECT 3, 0, 'accounts by class: ' || string_agg(class || '=' || c, ' ' ORDER BY class)
      FROM (SELECT class, count(*) c FROM acct GROUP BY 1) t
    UNION ALL
    SELECT 4, 0, 'rows by status/recurrence/deleted: '
           || coalesce(string_agg(status || '/' || recurrence || '/'
                                  || CASE WHEN deleted THEN 'deleted' ELSE 'kept' END || '=' || c,
                                  ' ' ORDER BY status, recurrence, deleted), 'none')
      FROM (SELECT status, recurrence, deleted, count(*) c FROM r GROUP BY 1, 2, 3) t
    UNION ALL
    SELECT 5, 0, 'rows by class: '
           || coalesce(string_agg(class || '=' || c || ' (live ' || l || ')', ' ' ORDER BY class), 'none')
      FROM (SELECT class, count(*) c, count(*) FILTER (WHERE live) l FROM r GROUP BY 1) t
    UNION ALL
    SELECT 6, 0, 'predicted origin: ' || coalesce(string_agg(predicted || '=' || c, ' ' ORDER BY predicted), 'none')
      FROM (SELECT predicted, count(*) c FROM r GROUP BY 1) t
    UNION ALL
    SELECT 7, 0, 'predicted by class: '
           || coalesce(string_agg(class || '/' || predicted || '=' || c, ' ' ORDER BY class, predicted), 'none')
      FROM (SELECT class, predicted, count(*) c FROM r GROUP BY 1, 2) t
    UNION ALL
    SELECT 8, 0, 'reasons: ' || coalesce(string_agg(reason || '=' || c, ' ' ORDER BY reason), 'none')
      FROM (SELECT reason, count(*) c FROM r GROUP BY 1) t
    UNION ALL
    SELECT 9, 0, 'live rows counting in 2026-11=' || count(*) FILTER (WHERE counts_2026_11)
           || ' in 2026-12=' || count(*) FILTER (WHERE counts_2026_12)
           || ' possibly clamped month-end days (live, monthly)='
           || count(*) FILTER (WHERE possibly_clamped AND live)
      FROM r
    UNION ALL
    SELECT 10, 0, 'idempotency records: '
           || coalesce(string_agg(operation || '=' || c, ' ' ORDER BY operation), 'none')
      FROM (SELECT operation, count(*) c FROM mcp_idempotency_keys GROUP BY 1) t
    UNION ALL
    SELECT 11, 0, 'add_recurring_expense records: total=' || count(*)
           || ' not_array=' || count(*) FILTER (WHERE jsonb_typeof(resource_ids) <> 'array')
      FROM mcp_idempotency_keys WHERE operation = 'add_recurring_expense'
    UNION ALL
    SELECT 12, 0, 'add_recurring_expense ids not resolving to a row of the same user=' || count(*)
      FROM made m
     WHERE NOT EXISTS (SELECT 1 FROM scheduled_expenses se
                        WHERE se.id::text = m.expense_id AND se.user_id = m.user_id)
    UNION ALL
    SELECT 50, row_number() OVER (ORDER BY class, label, scheduled_date, short_id),
           'row|' || short_id || '|' || label || '|' || class || '|' || category || '|' || amount
           || '|' || recurrence || '|' || status || '|' || scheduled_date
           || '|' || CASE WHEN deleted THEN 'deleted' ELSE 'kept' END
           || '|created ' || to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD')
           || '|' || predicted || '|' || reason
           || '|nov=' || counts_2026_11 || ' dec=' || counts_2026_12
           || CASE WHEN possibly_clamped THEN '|requested_day_unknown_possibly_clamped' ELSE '' END
      FROM r
     WHERE :per_row = 1
    UNION ALL
    SELECT 90, 0, 'sums by status: '
           || coalesce(string_agg(status || ' n=' || c || ' sum=' || s, ' ' ORDER BY status), 'none')
      FROM (SELECT status, count(*) c, sum(amount) s FROM scheduled_expenses GROUP BY 1) t
    UNION ALL
    SELECT 99, 0, 'digest(id, predicted origin)='
           || md5(coalesce(string_agg(id::text || ':' || predicted, ',' ORDER BY id), ''))
      FROM r
)
SELECT line FROM lines ORDER BY k, n;

\else
SELECT 'refused: needs alembic 0044 and scheduled_expenses without origin/day_of_month (found alembic '
       || coalesce((SELECT max(version_num) FROM alembic_version), 'none') || ')';
\endif

ROLLBACK;
