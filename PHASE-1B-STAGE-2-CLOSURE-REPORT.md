# Phase 1-B Stage 2 Closure Report

- **Project:** Enterprise Agent OS (`E:\openSpec\enterprise-agent-os`)
- **Stage:** 2 Closure — Database Security, API Runtime, Clean-Volume & OIDC Integrity
- **Date:** 2026-11-05
- **Status:** **ACCEPTED FOR STAGE 2** (all required closure gates executed; project-owner review still required before Stage 3)
- **Baseline HEAD:** `060755cb8a46eef74f54ca3a494acf915a7d0254` (`master`)
- **Commits created by this closure:** None
- **Stage 3 started:** No

This report supersedes the earlier Stage 2 interim `PARTIAL` status. The earlier blocker — API image
build and runtime switch — is resolved and verified.

## 1. Completed

### 1.1 API image build

The official `files.pythonhosted.org` CDN stalled on large wheel downloads. The build was changed to:

- export exact pinned requirements and hashes from the existing frozen `backend/uv.lock`;
- install through a configurable trusted PyPI mirror;
- verify every artifact with `pip --require-hashes`;
- install `uv==0.12.3` through the same configured index;
- keep all dependency versions unchanged.

The final image built successfully:

| Item                | Value                                                                     |
| ------------------- | ------------------------------------------------------------------------- |
| Image               | `enterprise-agent-os-api:latest`                                          |
| Image ID            | `sha256:4c6e3293381019dd58bd1714ef08356da9d700da09ba6c648b320c536699867e` |
| Created             | `2026-11-05T12:26:06.905637285Z`                                          |
| Mirror used locally | `https://pypi.tuna.tsinghua.edu.cn/simple`                                |
| Clean-volume image  | `eaos-stage2-clean-api:latest`                                            |

The image contains the current source (host/image hashes match), the new `0003` migration, and the
non-migrating entrypoint. It does not contain `.env`. See
[STAGE-2-CLOSURE-API-BUILD-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-API-BUILD-REPORT.md).

### 1.2 API runtime security

The API now runs with `eaos_app`, not `eaos`:

- API Compose environment: `APP_DB_USER` / `APP_DB_PASSWORD`;
- migration path: `scripts/migrate.ps1` using `.env` `eaos` credentials;
- API entrypoint: Uvicorn only; no Alembic;
- actual API database query: `('eaos_app', 'eaos_app', 'enterprise_agent_os')`;
- live Uvicorn session visible in `pg_stat_activity` as `eaos_app`;
- liveness 200, readiness 200, read-only Agents API 200;
- PostgreSQL stop → readiness 503; restart → readiness 200;
- API `alembic current` → permission denied on `alembic_version`;
- Alembic head remained `0003_oidc_pair_constraint` throughout API startup.

All real PostgreSQL negative tests passed: table-level SELECT denied, email/display_name denied,
`SELECT *` denied, writes/TRUNCATE denied, tenant/membership access denied, DDL denied, `SET ROLE eaos`
denied. See
[STAGE-2-CLOSURE-RUNTIME-SECURITY-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-RUNTIME-SECURITY-REPORT.md).

### 1.3 Clean-volume initialization

Isolated project `eaos-stage2-clean` initialized fresh:

- PostgreSQL 15432, Redis 16379, OPA 18181, Keycloak 18180, API 18000;
- new volumes:
  `eaos-stage2-clean_postgres-data`, `eaos-stage2-clean_redis-data`,
  `eaos-stage2-clean_keycloak-db-data`;
- migrations run as `eaos` from `0001` to `0003`;
- `eaos_app` created with correct attributes and column grants;
- clean Keycloak DB was separate, no host port, 101 tables;
- test Realm/clients/direct-grant isolation passed;
- clean API ran as `eaos_app` and readiness passed;
- existing development volumes were not deleted or renamed;
- clean containers were stopped but clean volumes were intentionally retained.

See
[STAGE-2-CLOSURE-CLEAN-VOLUME-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-CLEAN-VOLUME-REPORT.md).

### 1.4 OIDC pair integrity

The audit found `0002` did not reject one-sided issuer/subject mappings. Added independent
`0003_oidc_pair_constraint`:

- both NULL allowed;
- both set allowed;
- issuer-only rejected;
- subject-only rejected;
- duplicate pair rejected;
- same subject/different issuer allowed;
- same issuer/different subject allowed;
- no permanent test rows;
- `eaos_app` column grants unchanged;
- upgrade/downgrade/re-upgrade verified.

There were two initial migration defects that were corrected and retained in evidence:

1. revision ID exceeded `alembic_version.version_num VARCHAR(32)`;
2. naming convention produced a double-prefixed constraint name. The final migration uses explicit SQL
   for `ck_users_oidc_identity_pair`.

See
[STAGE-2-CLOSURE-OIDC-CONSTRAINT-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-OIDC-CONSTRAINT-REPORT.md).

## 2. Verified Test Results

| Gate                                      | Actual result           |
| ----------------------------------------- | ----------------------- |
| API image build                           | PASS                    |
| New entrypoint inside image               | PASS                    |
| API runtime `eaos_app`                    | PASS                    |
| API does not run Alembic                  | PASS                    |
| API liveness                              | 200                     |
| API readiness                             | 200                     |
| API DB-down readiness                     | 503                     |
| API DB-restored readiness                 | 200                     |
| API DB identity                           | `eaos_app` / `eaos_app` |
| Restricted columns/writes/DDL             | PASS (denied)           |
| Clean-volume bootstrap                    | PASS                    |
| Clean Keycloak test overlay               | PASS                    |
| OIDC pair constraint                      | PASS                    |
| `0003` migration rollback                 | PASS                    |
| Backend Ruff / format / pytest            | PASS; 22 tests          |
| Frontend Prettier / ESLint / TypeScript   | PASS                    |
| Vitest                                    | 16 passed               |
| Production build                          | PASS                    |
| Playwright behavior tests                 | 5 passed                |
| Compose base/test/clean config validation | PASS                    |
| Existing development volumes intact       | PASS                    |
| Secrets absent from tracked files         | PASS                    |

The Playwright screenshot-generating spec was not run because it overwrites tracked
`docs/screenshots`; the five behavior tests passed against the `eaos_app` API.

## 3. Failed / Corrected Attempts

No remaining test failure is being hidden:

- API build attempts 1–2 stalled on the official package CDN; resolved with the trusted mirror and
  hash-verified export. Logs: `api-build.log`, `api-build-retry.log`.
- OIDC `0003` first attempted a revision ID > 32 characters; migration rolled back; shortened ID fixed
  it. Log: `migration-0003.log`.
- OIDC constraint initial name was double-prefixed; corrected via explicit SQL and revalidated.
- Clean Keycloak provisioning initially hit a PowerShell null-array bug; script was corrected to parse
  list responses and use the creation `Location`; final clean test passed. Log:
  `clean-volume-keycloak-tests.log`.

## 4. Database Final State

- Alembic head: `0003_oidc_pair_constraint`
- Users count: 0
- Tenants count: 0
- Tenant memberships count: 0
- `eaos_app`: non-superuser, no BYPASSRLS, no inherit, no `eaos` membership
- users table-level SELECT: false
- allowed columns: `id`, `oidc_issuer`, `oidc_subject`, `is_active`
- restricted: `email`, `display_name`, timestamps
- Keycloak DB: separate `keycloak` database/user; no host port
- No permanent OIDC test rows; migration test transactions rolled back

## 5. Container and Volume State

All containers are stopped:

- dev project: API, PostgreSQL, Redis, OPA, Keycloak, Keycloak DB — stopped
- clean project: API, PostgreSQL, Redis, OPA, Keycloak, Keycloak DB — stopped

Original development volumes remain:

- `enterprise-agent-os_postgres-data`
- `enterprise-agent-os_redis-data`
- `enterprise-agent-os_keycloak-db-data`

Clean test volumes remain retained for review:

- `eaos-stage2-clean_postgres-data`
- `eaos-stage2-clean_redis-data`
- `eaos-stage2-clean_keycloak-db-data`

No volume was deleted. Clean-volume cleanup is intentionally left to the project owner.

## 6. Git Status

- HEAD remains `060755cb8a46eef74f54ca3a494acf915a7d0254`.
- No commit was created.
- Stage 1 and Stage 2/Closure changes remain uncommitted.
- `.env` and `.env.stage2-clean` are ignored; generated secrets are not tracked.
- New closure reports and evidence are untracked until the owner reviews/commits.

## 7. Residual Risks

1. Keycloak still logs a hostname v1 option warning (`KC_HOSTNAME_PORT`); issuer behavior is correct.
2. Keycloak runs in development mode; production TLS/hardening is out of scope.
3. The API app role intentionally lacks tenant/membership/Agent-table grants until later phases.
4. Column grants do not prevent enumeration of granted identity fields by a compromised app.
5. `users` has no RLS; no user-directory API exists yet, but later IdentityRepository/API controls are
   still required.
6. Local Keycloak test users and clean test data remain in stopped test volumes.
7. The Docker build relies on a configurable trusted mirror in this environment; default official PyPI
   remains configured for environments where it is reachable.
8. No remote CI run or production deployment is claimed.

## 8. Next Stage

Stage 2 is complete and accepted for its defined scope. **Do not start Stage 3** without project-owner
approval. Stage 3 will add IdentityRepository/JWT application integration; it must use the existing
`eaos_app` column grants and must not reuse Direct Access Grant as a production login mechanism.

## 9. Evidence

Closure reports:

- [STAGE-2-CLOSURE-API-BUILD-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-API-BUILD-REPORT.md)
- [STAGE-2-CLOSURE-RUNTIME-SECURITY-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-RUNTIME-SECURITY-REPORT.md)
- [STAGE-2-CLOSURE-CLEAN-VOLUME-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-CLEAN-VOLUME-REPORT.md)
- [STAGE-2-CLOSURE-OIDC-CONSTRAINT-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-2-CLOSURE-OIDC-CONSTRAINT-REPORT.md)

Raw evidence directory:
`openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-2-closure/`

Key raw files:

- `api-build-final.log`
- `api-image-source-hashes-final.log`
- `api-runtime-identity-final.log`
- `api-readiness-final.log`
- `api-alembic-denied.log`
- `db-privilege-tests.log`
- `migration-0003.log`
- `oidc-constraint-tests.log`
- `clean-volume-bootstrap.log`
- `clean-volume-keycloak-tests.log`
- `clean-volume-api.log`
- `backend-regression.log`
- `frontend-regression.log`
- `playwright-regression.log`
