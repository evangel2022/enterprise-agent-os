# Stage 2 Closure — Runtime Security Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Result:** **PASS**
- **Scope:** API runtime credential separation, actual database identity, health/readiness recovery,
  migration denial, and real PostgreSQL negative tests.

## 1. Compose Credential Boundary

| Path                                  | Credential                       |
| ------------------------------------- | -------------------------------- |
| API runtime                           | `eaos_app`                       |
| Migration/bootstrap                   | `eaos` via `scripts/migrate.ps1` |
| API entrypoint                        | Uvicorn only; no Alembic         |
| API container `POSTGRES_USER`         | `eaos_app`                       |
| Bootstrap password in API environment | no                               |

The API Compose environment uses `${APP_DB_USER}` and `${APP_DB_PASSWORD}`. The separate migration script
loads the existing `.env` `POSTGRES_USER=eaos` credential. Secrets are injected from ignored `.env`, not
baked into the image.

Raw: [api-runtime.log](evidence/stage-2-closure/api-runtime.log).

## 2. Actual Runtime Database Identity

The API container's actual runtime configuration was queried with a Python/SQLAlchemy connection created
inside that container from `app.core.config` and `app.core.database`:

```text
('eaos_app', 'eaos_app', 'enterprise_agent_os')
```

The live Uvicorn pool session was separately visible in PostgreSQL:

```text
usename = eaos_app, state = idle
```

`eaos_app` has no membership in `eaos`, no `SET ROLE` path, and no superuser/BYPASSRLS. The live API
session is therefore the intended application role. The query ran in an ephemeral connection built from
the API container configuration, not through a business endpoint; no new API surface was added.

Raw: [api-runtime-identity-final.log](evidence/stage-2-closure/api-runtime-identity-final.log).

## 3. API Health and Dependency Recovery

| Check                            | Result                                   |
| -------------------------------- | ---------------------------------------- |
| Liveness `/api/v1/health`        | HTTP 200                                 |
| Readiness `/api/v1/health/ready` | HTTP 200                                 |
| Read-only Agents API             | HTTP 200; seed inventory still available |
| PostgreSQL stopped               | readiness HTTP 503; `postgresql=down`    |
| PostgreSQL restarted             | readiness HTTP 200; PostgreSQL `up`      |
| Redis/OPA                        | remained up; readiness reflects them     |
| API startup logs                 | no Alembic/migration execution           |
| Alembic head before/after API    | `0003_oidc_pair_constraint`, unchanged   |

Raw:

- [api-runtime.log](evidence/stage-2-closure/api-runtime.log)
- [api-readiness-final.log](evidence/stage-2-closure/api-readiness-final.log)

## 4. API Cannot Execute Migrations

The built image contains Alembic as a tool, but its entrypoint does not invoke it. Running
`docker compose exec -T api alembic current` failed:

```text
permission denied for table alembic_version
exit code 1
```

The Alembic version remained `0003_oidc_pair_constraint`; no schema change occurred. This proves the
runtime credential cannot read the migration table and therefore cannot run migrator behavior.

Raw: [api-alembic-denied.log](evidence/stage-2-closure/api-alembic-denied.log).

## 5. Real PostgreSQL Permission Tests

The complete test suite was rerun against the actual `eaos_app` role after `0003`:

| Test                                                     | Result  |
| -------------------------------------------------------- | ------- |
| Role is non-superuser / no BYPASSRLS                     | PASS    |
| No `eaos` membership / `SET ROLE eaos`                   | denied  |
| Table-level SELECT on users                              | false   |
| `SELECT * FROM users`                                    | denied  |
| Allowed identity columns (`id`, issuer, subject, active) | allowed |
| `email` / `display_name`                                 | denied  |
| INSERT/UPDATE/DELETE/TRUNCATE users                      | denied  |
| INSERT/UPDATE/DELETE/TRUNCATE tenants/memberships        | denied  |
| Read tenants/memberships/alembic_version                 | denied  |
| CREATE/ALTER/DROP application objects                    | denied  |
| Identity lookup by issuer+subject with temporary fixture | PASS    |
| Fixture cleanup / final users row count                  | 0       |

Raw: [db-privilege-tests.log](evidence/stage-2-closure/db-privilege-tests.log).

The temporary identity fixture was inserted through `eaos`, read through allowed columns as `eaos_app`,
then deleted. No permanent user data was created.

## 6. API Runtime Behavior

The current API remains the Phase 1-A read-only seed API. No OIDC login, JWT middleware, `/me`, tenant
middleware, RLS application integration, Agent CRUD, or Console authentication was added. The runtime
role switch does not claim those features.

## 7. Boundary

- The API can read health data with `SELECT 1`; it does not have broad table access.
- The app role is intentionally not allowed to read `tenants` or `membership` tables yet; those grants
  belong to the later tenant/RLS integration stage.
- The app role's users access is column-level only; column grants do not prevent enumeration of the
  granted identity fields by a compromised credential.
- No secret value was printed or committed.
