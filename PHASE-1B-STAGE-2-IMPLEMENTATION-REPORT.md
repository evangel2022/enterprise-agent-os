# Phase 1-B Stage 2 — Implementation Report

- **Project:** Enterprise Agent OS (`E:\openSpec\enterprise-agent-os`)
- **Stage:** 2 — Database Security, Users Column Grants & Keycloak Infrastructure
- **Date:** 2026-11-05
- **Status:** **PARTIAL (historical) — superseded by [Stage 2 Closure](PHASE-1B-STAGE-2-CLOSURE-REPORT.md)**
- **Baseline HEAD:** `060755cb8a46eef74f54ca3a494acf915a7d0254` (`master`)
- **Commits created by this stage:** None
- **Scope boundary:** no OIDC application login, JWT middleware, RLS application integration, Agent CRUD,
  or Console authentication was implemented.

## 1. Summary

Stage 2 delivered:

1. a verified custom PostgreSQL backup and isolated restore;
2. the approved minimal OIDC identity-column migration;
3. a least-privilege `eaos_app` role;
4. column-level `users` grants with real PostgreSQL negative tests;
5. a fully isolated Keycloak PostgreSQL database and Keycloak 26.8.1 service on host port 8180;
6. a test-only realm/client configuration and genuine Direct Access Grant token;
7. explicit migration separation in the API source and scripts;
8. Stage 2 evidence and reports.

The API container **was not switched** to `eaos_app`. The Docker image rebuild stalled on large package
downloads from `files.pythonhosted.org`. The existing API image and existing `eaos` credential remain in
place; no runtime-switch claim is made.

## 2. Implemented

- **Backup/recovery:** custom-format `pg_dump`, SHA-256, isolated restore, schema/head/row verification.
- **Schema:** `0002_oidc_identity_columns` adds nullable `oidc_issuer`, `oidc_subject`, and
  `uq_users_oidc_identity`; real upgrade/downgrade/re-upgrade passed.
- **Role:** `eaos_app` with `LOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE`,
  `NOINHERIT`; no owner/membership/DDL rights.
- **Users grants:** column-level SELECT only on `id`, `oidc_issuer`, `oidc_subject`, `is_active`.
  No table-level SELECT; no write/DDL rights.
- **Secret provisioning:** additive `.env` generation for app DB, Keycloak DB/admin, and test-user
  secrets; no values printed.
- **Keycloak:** dedicated `keycloak-db`, separate volume, internal-only DB network, Keycloak 26.8.1
  pinned by digest, loopback host port 8180, readiness health check, bounded resources.
- **Realm:** test-only realm overlay (`docker-compose.test.yml`), test-direct client and test SPA client,
  no realm import in the base topology.
- **Provisioning:** real Keycloak Admin API test-user creation and genuine Direct Grant token check.
- **Migration boundary:** API entrypoint no longer runs Alembic; `scripts/migrate.ps1` runs migrations
  through the `eaos` bootstrap credential.
- **Documentation:** README/DEVELOPMENT/architecture/API/backend READMEs updated for the new role,
  migration, and Keycloak commands.

## 3. Verified

| Verification                            | Actual result                                                                   |
| --------------------------------------- | ------------------------------------------------------------------------------- |
| Backup SHA-256/size                     | `B506DF83C4C3D57D0C7C07EC743BF8ADEF33BC07AAD561ACFCE0707654686787`, 8,962 bytes |
| Restore to isolated DB                  | PASS; Alembic `0001_initial_tenancy`, row counts `0/0/0`                        |
| Migration `0002` upgrade                | PASS                                                                            |
| Migration `0002` downgrade              | PASS                                                                            |
| Re-upgrade/final head                   | PASS; `0002_oidc_identity_columns`                                              |
| `eaos_app` attributes                   | non-superuser, non-BYPASSRLS, no CREATEDB/CREATEROLE, no inherit                |
| `eaos_app` membership in `eaos`         | none                                                                            |
| `SET ROLE eaos`                         | denied                                                                          |
| Database/schema/table ownership         | `eaos`; schema `pg_database_owner`                                              |
| Users table-level SELECT                | false                                                                           |
| Approved users columns                  | `id`, `oidc_issuer`, `oidc_subject`, `is_active` only                           |
| `email`/`display_name` read             | denied                                                                          |
| `SELECT * FROM users`                   | denied                                                                          |
| Users writes/TRUNCATE                   | denied                                                                          |
| Tenants/memberships reads/writes        | denied                                                                          |
| DDL / alembic access                    | denied                                                                          |
| PUBLIC/inherited/default ACL escalation | none found                                                                      |
| Real identity lookup with fixture       | PASS; fixture cleaned up                                                        |
| Keycloak 26.8.1 image digest            | PASS — `sha256:3f3c5f8...`                                                      |
| Keycloak health                         | healthy                                                                         |
| Keycloak host port                      | `127.0.0.1:8180 -> 8080`                                                        |
| Keycloak DB isolation                   | separate DB, no host port, internal-only network                                |
| Test realm discovery/issuer             | PASS — `http://localhost:8180/realms/enterprise-agent-os-test`                  |
| Direct Grant test client                | enabled only on test-direct client                                              |
| Test SPA Direct Grant                   | disabled; password grant rejected                                               |
| Genuine direct token                    | PASS; expected issuer, API audience, subject                                    |
| Test realm base isolation               | base topology imports no realm; only test overlay mounts it                     |
| Secrets in tracked files                | none of the generated secret values found                                       |
| Prettier / ESLint / TypeScript          | PASS                                                                            |
| Vitest                                  | 16 passed                                                                       |
| Frontend build                          | PASS                                                                            |
| Ruff / pytest                           | PASS; 22 passed                                                                 |
| Playwright behavior suite               | 5 passed                                                                        |
| Compose base/test config                | PASS                                                                            |

## 4. Not Implemented / Blocked

- **API runtime switch to `eaos_app`: not performed.**
  - Two Docker image builds stalled while `uv sync` downloaded large wheels from
    `files.pythonhosted.org`; the builds were stopped.
  - The existing API image is stale relative to the source entrypoint.
  - Compose API credential remains the existing `eaos`.
  - No API container health/readiness test with `eaos_app` is claimed.
- **API container migration boundary runtime verification:** source-only; image not rebuilt.
- **Local application user/membership mapping for the Keycloak test user:** not implemented; Stage 3.
- **Clean-volume bootstrap verification:** not performed; only the existing Phase 1-A volume was tested.
- **OIDC application login, JWT validation, `/me`, protected routes, RLS application integration,
  Agent CRUD, Console authentication:** intentionally out of Stage 2.
- **Production Keycloak deployment/TLS/realm:** not implemented.
- **Execution of the screenshot-generating Playwright suite:** not run because it overwrites tracked
  `docs/screenshots`; 5 behavior tests were run.

## 5. Failed Tests

No security assertion failed. The only execution blocker was the Docker image build:

- Build attempt 1: aborted after long stall.
- Build attempt 2: aborted after long stall; `pydantic-core` eventually downloaded after 678s, but
  remaining large packages did not progress.
- Subsequent container/runtime switch test: not executed because the image was not produced.

This is recorded as **BLOCKED**, not PASS.

## 6. Residual Risks

1. API still has the old image/entrypoint behavior if started without a rebuild; source changes are not
   deployed in the image.
2. API runtime still uses `eaos`; least-privilege runtime is provisioned but not active.
3. Column-level grants do not prevent enumeration of granted columns by a compromised application.
4. `users` has no RLS; user-directory/API restrictions remain mandatory.
5. Keycloak logs a hostname v1 option warning; local issuer is correct.
6. Keycloak runs in development mode; no production hardening/TLS.
7. No clean-volume role/realm/bootstrap test yet.
8. No Stage 2 screenshots or remote CI evidence.

## 7. Database Changes

- Migration `0002_oidc_identity_columns`:
  - add `users.oidc_issuer varchar(255) null`;
  - add `users.oidc_subject varchar(255) null`;
  - add unique constraint `uq_users_oidc_identity`.
- New role `eaos_app`.
- Users table grants:
  - `SELECT (id, oidc_issuer, oidc_subject, is_active)`;
  - no table-level SELECT, no writes, no DDL.
- New Keycloak PostgreSQL database and role `keycloak` (separate from application roles).
- No user/tenant/membership data rows created or changed; final counts `0/0/0`.
- Temporary test fixture was deleted; verification databases were dropped.

## 8. Container State

At handoff all local containers are **stopped**:

- `enterprise-agent-os-postgres-1` — Exited (0)
- `enterprise-agent-os-redis-1` — Exited (0)
- `enterprise-agent-os-opa-1` — Exited (0)
- `enterprise-agent-os-keycloak-db-1` — Exited (0)
- `enterprise-agent-os-keycloak-1` — Exited (143 after explicit SIGTERM stop)

Persistent volumes retained:

- `enterprise-agent-os_postgres-data`
- `enterprise-agent-os_redis-data`
- `enterprise-agent-os_keycloak-db-data` (new)

No volumes were deleted. The API container is not running.

## 9. Git Status

No commit was created. Stage 1 changes remain uncommitted, and Stage 2 adds:

- modified: `.env.example`, README/docs, compose, API entrypoint, model, scripts, OpenSpec design/tasks;
- new: `0002_oidc_identity_columns.py`, Keycloak realm JSON, compose test overlay, Postgres role SQL,
  bootstrap/security/test scripts, Stage 2 reports, and evidence.

`.env` is ignored and contains generated local secrets only. No generated secret value was found in
tracked files.

## 10. Acceptance Gates

| Gate                                                     | Status                                                                                                |
| -------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Original database backup created                         | PASS                                                                                                  |
| Backup restored and verified in isolation                | PASS                                                                                                  |
| `eaos_app` created with required attributes              | PASS                                                                                                  |
| `eaos_app` cannot assume `eaos`                          | PASS                                                                                                  |
| Database/schema/table ownership verified                 | PASS                                                                                                  |
| Users table-level SELECT denied                          | PASS                                                                                                  |
| Only approved users columns readable                     | PASS                                                                                                  |
| Restricted-column negative tests on real PostgreSQL      | PASS                                                                                                  |
| Users writes and DDL denied                              | PASS                                                                                                  |
| No accidental PUBLIC/inherited grants                    | PASS                                                                                                  |
| Keycloak PostgreSQL isolated                             | PASS                                                                                                  |
| Keycloak 26.8.1 on host port 8180                        | PASS                                                                                                  |
| Test realm and test-only client configured               | PASS                                                                                                  |
| Direct Access Grant isolated from SPA/production clients | PASS                                                                                                  |
| Secrets excluded from Git                                | PASS                                                                                                  |
| Migration and rollback boundary verified                 | **PARTIAL** — DB migration/downgrade and source entrypoint verified; API image/runtime switch blocked |
| Stage 2 evidence and reports complete                    | PASS                                                                                                  |

**Stage 2 is not fully accepted due to the API runtime image/switch blocker.** The database and Keycloak
security objectives are complete as scoped.

## 11. Next Steps

1. Resolve the Docker/PyPI CDN download stall and rebuild the API image from the frozen lockfile.
2. Run the API container with `eaos_app`, verify health/readiness, no automatic Alembic execution, and
   the current read-only API behavior.
3. Verify the same bootstrap/role/realm flow from a clean volume.
4. Obtain architecture review and explicitly authorize Stage 3 (IdentityRepository/JWT integration).
5. Do not start Stage 3 before that review.

## 12. Evidence

Stage 2 reports:

- [STAGE-2-DATABASE-BACKUP-AND-RECOVERY.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-DATABASE-BACKUP-AND-RECOVERY.md)
- [STAGE-2-DB-ROLE-AND-GRANT-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-DB-ROLE-AND-GRANT-REPORT.md)
- [STAGE-2-KEYCLOAK-INFRASTRUCTURE.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-KEYCLOAK-INFRASTRUCTURE.md)
- [STAGE-2-SECURITY-TEST-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-SECURITY-TEST-REPORT.md)

Raw evidence:
`openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-2/`
