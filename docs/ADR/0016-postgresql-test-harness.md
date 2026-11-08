# ADR-0016: Isolated PostgreSQL Test Harness

- **Status:** Accepted for implementation (F1); runtime execution pending F2
- **Date:** 2026-11-06
- **Phase:** 1-B, Stage 6.0-H2-R3-F1
- **Related:** [ADR-0014](0014-runtime-credential-separation.md),
  [ADR-0015](0015-python-313-security-exception.md), R3-E final design

## Context

The project needs real PostgreSQL evidence for RLS, tenant context, UoW, Agent Registry, RBAC and
ETag behavior. SQLite unit tests cannot provide that evidence. The harness must not use production
credentials, protected Windows files, or a host-published PostgreSQL port.

## Decision

Use one disposable PostgreSQL cluster/network/volume per run with two application identities:

- **Runtime:** `eaos_app`, `LOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT`, per-run random secret file,
  no memberships, no database/table/schema ownership, column grants only, RLS enforced.
- **Migration:** `eaos_test_migration_<runid>`, `LOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT`,
  separate secret file; owns only the disposable database/schema/migration objects.
- **Bootstrap:** container superuser, used only for setup/seed/teardown; never in runtime tests.
- A locked `eaos` sentinel role satisfies the existing `pg_has_role(...,'eaos','MEMBER')` guard;
  it is not granted to runtime or migration.
- A `public.eaos_test_run_marker` row is created before Alembic and checked before migrations.
- Alembic test path is selected only by exact `EAOS_TEST_MIGRATION_MARKER`; unknown test variables,
  missing markers, run ID/database/role mismatches, and missing secret files fail closed.
- SQLAlchemy `URL.create()` constructs runtime/migration URLs; no raw/empty-username DSN is accepted.
- Production `get_migration_settings()` continues to read only the protected migration file.

The runtime role name remains `eaos_app` because current migrations, RLS policies, and the runtime
guard hardcode it. A dynamic runtime role would require parameterizing production migrations and is
out of scope.

## Consequences

- The harness can exercise the real RLS/Agent/RBAC code without a host port.
- Test configuration is explicit and cannot silently fall back to production configuration.
- Migration role non-superuser execution still must be proven in F2; no claim is made here.
- The harness requires a verified Python 3.13.17 image and offline Linux cp313 wheel bundle before
  execution.
- SQLite remains unit-test evidence only; it is not PostgreSQL RLS evidence.
