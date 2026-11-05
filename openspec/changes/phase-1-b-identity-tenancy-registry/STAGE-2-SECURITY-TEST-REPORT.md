# Stage 2 — Security Test Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Scope:** real PostgreSQL privilege tests, Keycloak infrastructure, migration/recovery, secret
  exclusion, and regression checks.
- **Result:** **PASS for all executed security assertions. One runtime verification is blocked:** the API
  image rebuild did not complete, so the API was not switched to `eaos_app`.

## 1. Environment

| Item                    | Value                                                         |
| ----------------------- | ------------------------------------------------------------- |
| PostgreSQL              | 16.15                                                         |
| Application DB          | `enterprise_agent_os`                                         |
| Bootstrap role          | `eaos` (superuser, owner)                                     |
| Runtime role under test | `eaos_app`                                                    |
| Keycloak                | 26.8.1, host port 8180                                        |
| Keycloak DB             | separate `keycloak` database, internal network, no host port  |
| Test transport          | actual `psql` TCP connections inside the PostgreSQL container |
| SQLite use              | none for DB privilege tests                                   |

## 2. Backup and Recovery

| Test                                                 | Result |
| ---------------------------------------------------- | ------ |
| Custom-format backup created before migration/grants | PASS   |
| SHA-256 recorded                                     | PASS   |
| Restore into isolated verification DB                | PASS   |
| Restored Alembic head `0001_initial_tenancy`         | PASS   |
| Restored schema and users columns                    | PASS   |
| Restored row counts `0/0/0`                          | PASS   |
| Verification databases dropped                       | PASS   |
| Existing data overwritten                            | NO     |

Evidence: [STAGE-2-DATABASE-BACKUP-AND-RECOVERY.md](STAGE-2-DATABASE-BACKUP-AND-RECOVERY.md),
[restore-verify.log](evidence/stage-2/restore-verify.log),
[restore-rowcounts.log](evidence/stage-2/restore-rowcounts.log).

## 3. Database Role and Grants

### Role attributes

`eaos_app` is `LOGIN=true`, `SUPERUSER=false`, `BYPASSRLS=false`, `CREATEDB=false`,
`CREATEROLE=false`, `INHERIT=false`. It is not the database/schema/table owner and has no membership
in `eaos`.

| Test                                      | Result  |
| ----------------------------------------- | ------- |
| `pg_has_role('eaos_app','eaos','MEMBER')` | false   |
| `SET ROLE eaos`                           | denied  |
| Role membership rows for `eaos_app`       | none    |
| Database/schema/table ownership check     | correct |

### users privileges

| Test                                                          | Result  |
| ------------------------------------------------------------- | ------- |
| Table-level SELECT                                            | false   |
| `SELECT * FROM users`                                         | denied  |
| Read `id`, `oidc_issuer`, `oidc_subject`, `is_active`         | allowed |
| Read `email`                                                  | denied  |
| Read `display_name`                                           | denied  |
| Identity lookup by `(issuer, subject)` with temporary fixture | PASS    |
| INSERT users                                                  | denied  |
| UPDATE users                                                  | denied  |
| DELETE users                                                  | denied  |
| TRUNCATE users                                                | denied  |
| PUBLIC grants on users                                        | none    |
| Inherited/default ACL grants                                  | none    |
| DDL: CREATE TABLE / ALTER users / DROP users                  | denied  |
| Read tenants, memberships, alembic_version                    | denied  |
| INSERT/UPDATE/DELETE/TRUNCATE tenants                         | denied  |
| INSERT/UPDATE/DELETE/TRUNCATE tenant_memberships              | denied  |
| App role `SELECT 1` / connection                              | PASS    |
| Fixture cleanup / final users row count                       | 0       |

The temporary fixture was inserted through `eaos`, read through `eaos_app`, then deleted. No existing
rows were changed.

Raw:

- [db-security-tests.log](evidence/stage-2/db-security-tests.log)
- [role-inspection.log](evidence/stage-2/role-inspection.log)
- [public-inherited-grants.log](evidence/stage-2/public-inherited-grants.log)
- [final-database-state.log](evidence/stage-2/final-database-state.log)

## 4. Migration Boundary and Rollback

| Test                                   | Result                       |
| -------------------------------------- | ---------------------------- |
| `0002` upgrade on real PostgreSQL      | PASS                         |
| `0002` downgrade to `0001`             | PASS                         |
| Re-upgrade to `0002`                   | PASS                         |
| Final head                             | `0002_oidc_identity_columns` |
| Migration executed as `eaos`           | PASS                         |
| API entrypoint source contains Alembic | false                        |
| API entrypoint shell syntax            | PASS                         |
| API image rebuilt with new entrypoint  | **BLOCKED**                  |
| API container switched to `eaos_app`   | **NOT PERFORMED**            |

Evidence: [migration-0002.log](evidence/stage-2/migration-0002.log),
[api-build-blocker.txt](evidence/stage-2/api-build-blocker.txt),
[api-entrypoint-check.log](evidence/stage-2/api-entrypoint-check.log).

**Build blocker:** two Docker image builds stalled while `uv sync` downloaded large wheels from
`files.pythonhosted.org`; the second logged `pydantic-core` after 678 seconds but the remaining large
downloads did not progress. The builds were stopped. Docker could reach the PyPI simple index and the
old API image remains usable, but no new API image was produced. The API credential was therefore not
switched and no runtime-switch claim is made.

## 5. Keycloak Infrastructure

| Test                                                      | Result |
| --------------------------------------------------------- | ------ |
| Image digest matches Stage 1 lock                         | PASS   |
| Keycloak 26.8.1 container starts                          | PASS   |
| Host port 8180 mapped on loopback                         | PASS   |
| 8080 stunnel process untouched                            | PASS   |
| Keycloak readiness `healthy`                              | PASS   |
| Dedicated Keycloak PostgreSQL 16 database                 | PASS   |
| Keycloak DB has no host port                              | PASS   |
| Keycloak DB uses internal-only network                    | PASS   |
| Keycloak DB has 101 tables                                | PASS   |
| Base Compose imports no test realm                        | PASS   |
| Test overlay mounts the test realm                        | PASS   |
| Test Realm issuer/discovery                               | PASS   |
| Test direct client enables Direct Access Grant only       | PASS   |
| Test SPA client disables Direct Access Grant              | PASS   |
| SPA password-grant attempt rejected                       | PASS   |
| Genuine direct token has expected issuer/audience/subject | PASS   |
| Test user created in test realm only                      | PASS   |
| Test credentials absent from tracked files                | PASS   |

Evidence: [STAGE-2-KEYCLOAK-INFRASTRUCTURE.md](STAGE-2-KEYCLOAK-INFRASTRUCTURE.md),
[keycloak-realm-client-tests.log](evidence/stage-2/keycloak-realm-client-tests.log),
[keycloak-infra-verification.log](evidence/stage-2/keycloak-infra-verification.log).

## 6. Secret Exclusion

- `.env` is ignored by Git.
- Keycloak realm JSON has no users or passwords.
- `git grep` found no generated Stage 2 secret values in tracked files.
- No Keycloak token or password is written to evidence.
- No production secrets were added.

Evidence: [secrets-bootstrap.log](evidence/stage-2/secrets-bootstrap.log),
[secrets-scan-final.log](evidence/stage-2/secrets-scan-final.log).

## 7. Regression and Quality Gates

| Gate                                | Result    |
| ----------------------------------- | --------- |
| Prettier full repository            | PASS      |
| ESLint zero warnings                | PASS      |
| TypeScript strict                   | PASS      |
| Vitest                              | 16 passed |
| Frontend production build           | PASS      |
| Ruff lint / format                  | PASS      |
| pytest                              | 22 passed |
| Playwright behavior E2E             | 5 passed  |
| Compose base/test config validation | PASS      |

The Playwright screenshot-generating spec was not run because it rewrites tracked
`docs/screenshots` artifacts; no screenshot claim is made. The five behavior tests passed.

Raw:

- [local-quality-gates.log](evidence/stage-2/local-quality-gates.log)
- [playwright-stage2.log](evidence/stage-2/playwright-stage2.log)

## 8. Failed / Not Executed Tests

- **API image build:** not completed; external download stall. This is a blocker, not a PASS.
- **API runtime with `eaos_app`:** not executed because no rebuilt image.
- **API runtime switch:** not performed; Compose still uses `eaos`.
- **Clean-volume bootstrap verification:** not performed; existing volume only.
- **Local user/membership mapping for Keycloak test user:** not performed; Stage 3 work.
- **Application OIDC/JWT/RLS tests:** not in Stage 2 and not executed.

## 9. Residual Risks

1. API still runs the existing `eaos` credential if started; the target `eaos_app` runtime switch is
   pending.
2. The old API image's entrypoint still contains the old auto-migration behavior; the source entrypoint
   is fixed but the image is stale.
3. Column grants do not prevent enumeration of granted columns by a compromised app credential.
4. `users` has no RLS; no user-directory API exists yet, but application controls remain mandatory.
5. Keycloak hostname v1 option warning remains.
6. Local Keycloak is development mode; no production hardening/TLS.
7. The test realm is test-only; no production client was created.
