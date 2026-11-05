-- Stage 2 least-privilege runtime role.
--
-- Applied by scripts/bootstrap-stage2.ps1 through the bootstrap/migration role
-- (eaos). The password is read from the environment; it is never stored here.
-- This script is repeatable and only narrows/grant explicit runtime privileges.

\set ON_ERROR_STOP on
\getenv app_password EAOS_APP_PASSWORD

SELECT 'CREATE ROLE eaos_app LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'eaos_app')
\gexec

ALTER ROLE eaos_app
    LOGIN
    NOSUPERUSER
    NOBYPASSRLS
    NOCREATEDB
    NOCREATEROLE
    NOINHERIT
    PASSWORD :'app_password';

-- No elevated membership path.
REVOKE eaos FROM eaos_app;

-- Database/schema access is explicit and minimal.
REVOKE ALL PRIVILEGES ON DATABASE enterprise_agent_os FROM eaos_app;
GRANT CONNECT ON DATABASE enterprise_agent_os TO eaos_app;
REVOKE ALL PRIVILEGES ON SCHEMA public FROM eaos_app;
GRANT USAGE ON SCHEMA public TO eaos_app;

-- users is a global identity directory with column-level read access only.
-- No table-level SELECT and no write/DDL privileges are granted.
REVOKE ALL PRIVILEGES ON TABLE public.users FROM PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE public.users FROM eaos_app;
GRANT SELECT (id, oidc_issuer, oidc_subject, is_active)
    ON TABLE public.users
    TO eaos_app;
