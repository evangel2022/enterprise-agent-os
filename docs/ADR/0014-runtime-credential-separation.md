# ADR-0014: API Runtime and Migration Credential Separation

- **Status:** Partially implemented — AppSettings/launcher isolation implemented in Stage 6.0-H2-R2A;
  host Windows API identity and migration-file ACL isolation remain admin-gated
- **Date:** 2026-11-06
- **Phase:** 1-B
- **Related:** [ADR-0008](0008-tenant-isolation-and-rls.md),
  [ADR-0013](0013-tenant-selection.md), OpenSpec change
  `phase-1-b-identity-tenancy-registry`

## Context

The API runtime uses the least-privileged `eaos_app` PostgreSQL role. The migration/bootstrap identity
`eaos` owns schema and can bypass tenant RLS. If the API process also possesses the owner credential,
an API compromise can defeat the app-role separation.

The former single `Settings` model loaded `POSTGRES_USER` and `POSTGRES_PASSWORD` from the root `.env`
in every host-run API process, even though the API engine used only `APP_DB_USER`/`APP_DB_PASSWORD`.
The container path did not copy `.env`, but the separation was not enforced by the application model.

## Decision

Split runtime configuration into two models:

- `AppSettings` contains only API runtime settings: database host/port/database, app role/password,
  OIDC, Redis, OPA, CORS, and readiness settings. It has no owner username/password and no migration
  URL.
- `MigrationSettings` contains only migration/bootstrap settings: PostgreSQL host/port/database, owner
  username/password, and the migration URL. It is imported only by Alembic.

Additional rules:

- `AppSettings` reads process environment only (`env_file=None`); it does not configure the repository
  root `.env` as a source.
- `MigrationSettings` reads the migration-only `.env`; it is imported only by Alembic.
- Host launchers migrate first, remove owner variables, and start Uvicorn through
  `scripts/lib/run-api-allowlisted.ps1`, which clears inherited environment and sets only the explicit
  API allowlist.
- The API must start and pass the runtime database guard without `POSTGRES_PASSWORD`.
- The API image does not copy `.env`; the API container receives only app runtime secrets.
- A separate one-shot Compose `migrate` service receives only the migration owner variables.
- No secret is written to logs, exceptions, OpenAPI, health output, or reports.
- Host filesystem identity/ACL isolation is a separate control; process-environment isolation does not
  make the API identity unable to read a file.

## Consequences

- The API process has no owner credential in `Settings` or its intentional environment.
- A host-run API cannot accidentally use the migration credential for its engine.
- Migration remains an explicit separate command/service; the API never auto-migrates.
- Deployment must still protect the migration secret and must not mount `.env` into the API container.
- Existing `.env` values and the migration owner role are unchanged; no database rotation was required
  because no credential exposure was discovered in this review.

## Verification

- `AppSettings.model_config` has no root `.env` source; API startup/import does not import
  `MigrationSettings`.
- Host launcher probe confirms only the explicit API allowlist; no `POSTGRES_USER`/`POSTGRES_PASSWORD`.
- Full backend tests, Ruff, TypeScript typecheck, and OpenSpec strict pass.
- API image does not contain `/app/.env`.
- **NOT VERIFIED:** actual Uvicorn under a dedicated Windows API identity, non-admin SID, ACL
  Access Denied for the migration credential file, and migration identity access. These require an
  elevated administrator session and remain the Stage 6.0 H-2 blocker.
- Container API receives no `POSTGRES_PASSWORD`.
- Separate Compose migration service upgrades the disposable database to `0007_agent_rls_grants`.
- Unit tests assert `AppSettings` has no migration fields.
