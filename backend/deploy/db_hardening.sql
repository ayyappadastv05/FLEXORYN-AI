-- Flexoryn AI: least-privilege PostgreSQL setup (run once, as a database administrator).
--
--   psql "host=... dbname=postgres user=<admin>" \
--        -v db=fitnexa -v owner_pw="'<long random>'" -v app_pw="'<long random>'" -f deploy/db_hardening.sql
--
-- Two roles:
--   flexoryn_owner  owns the tables. Used ONLY to run `manage.py migrate` (DB_USER=flexoryn_owner for that one command).
--   flexoryn_app    used by the running web server (DB_USER=flexoryn_app). It can read and write rows, and nothing else:
--                   no DDL, no CREATE DATABASE, no superuser, no RLS bypass, and it cannot edit or erase the audit log.
--
-- Row-level access (which member sees which row) is enforced in the Django API layer, not by PostgreSQL row-level security.
-- See docs/SECURITY_AUDIT.md for the reasoning and for the tests that prove it.

\set ON_ERROR_STOP on

SELECT format('CREATE ROLE flexoryn_owner LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS', :owner_pw)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'flexoryn_owner') \gexec
SELECT format('CREATE ROLE flexoryn_app   LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS', :app_pw)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'flexoryn_app') \gexec

SELECT format('CREATE DATABASE %I OWNER flexoryn_owner ENCODING ''UTF8'' TEMPLATE template0', :'db')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db') \gexec

REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO flexoryn_owner, flexoryn_app;

\connect :db

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO flexoryn_owner;
GRANT USAGE ON SCHEMA public TO flexoryn_app;

-- Anything the owner creates later (new migrations) is automatically usable by the app role.
ALTER DEFAULT PRIVILEGES FOR ROLE flexoryn_owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO flexoryn_app;
ALTER DEFAULT PRIVILEGES FOR ROLE flexoryn_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO flexoryn_app;

-- Tables that already exist (a database migrated before this script ran).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO flexoryn_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO flexoryn_app;

-- The audit log is append-only for the application. Re-run this statement after the first migration creates the table.
DO $$ BEGIN
  IF to_regclass('public.audit_logs') IS NOT NULL THEN
    REVOKE UPDATE, DELETE, TRUNCATE ON public.audit_logs FROM flexoryn_app;
  END IF;
END $$;
