-- The database user of the daily backup job (docs/release/backups.md): it reads
-- every table and can change none.
--
-- Run once per environment as the database's owner; again after a restore into a
-- new database, because users are not in a copy:
--   PGOPTIONS="-c log_statement=none" psql "$DATABASE_URL" \
--        -v backup_password="$(cat password-file)" -f scripts/backup/backup_role.sql

\set ON_ERROR_STOP on

SELECT format('CREATE ROLE mita_backup LOGIN CONNECTION LIMIT 5 PASSWORD %L',
              :'backup_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mita_backup')
\gexec

SELECT format('GRANT CONNECT ON DATABASE %I TO mita_backup', current_database())
\gexec

-- PostgreSQL's own role for exactly this. It covers the tables of later
-- migrations too, so a new table can never be missing in a copy.
GRANT pg_read_all_data TO mita_backup;
ALTER ROLE mita_backup SET default_transaction_read_only = on;
