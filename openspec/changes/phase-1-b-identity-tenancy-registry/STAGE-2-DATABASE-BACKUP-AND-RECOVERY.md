# Stage 2 — Database Backup and Recovery Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Result:** **PASS** — backup and isolated restore were both verified before the approved schema change.
- **Scope:** PostgreSQL application database only. No destructive change was made before this report.

## 1. Baseline Before Backup

| Item                    | Actual value                                                                        |
| ----------------------- | ----------------------------------------------------------------------------------- |
| Database                | `enterprise_agent_os`                                                               |
| Database owner          | `eaos`                                                                              |
| Server                  | PostgreSQL 16.15 (Alpine, x86_64)                                                   |
| Alembic head            | `0001_initial_tenancy`                                                              |
| Users rows              | 0                                                                                   |
| Tenants rows            | 0                                                                                   |
| Tenant memberships rows | 0                                                                                   |
| Existing tables         | `alembic_version`, `users`, `tenants`, `tenant_memberships`                         |
| Method                  | `pg_dump -Fc` run inside the existing `postgres` container, then copied to the host |

The backup was taken after read-only inspection and before `0002_oidc_identity_columns`, the
`eaos_app` role, or any grant change.

## 2. Backup Artifact

| Item           | Value                                                              |
| -------------- | ------------------------------------------------------------------ |
| File           | `evidence/stage-2/backup/enterprise_agent_os_20261105T192735.dump` |
| Format         | PostgreSQL custom dump                                             |
| Size           | 8,962 bytes                                                        |
| SHA-256        | `B506DF83C4C3D57D0C7C07EC743BF8ADEF33BC07AAD561ACFCE0707654686787` |
| Dump exit code | 0                                                                  |
| Copy exit code | 0                                                                  |

Raw metadata: [backup-metadata.txt](evidence/stage-2/backup-metadata.txt).

The dump contains database objects and data only; it does not contain cluster role passwords.

## 3. Restore Verification

The dump was restored into isolated databases on the same PostgreSQL cluster:

1. `enterprise_agent_os_restore_verify_stage2`
2. `enterprise_agent_os_restore_verify_stage2_final` (explicit row-count recheck)

| Check             | Restored result                                                                           |
| ----------------- | ----------------------------------------------------------------------------------------- |
| Restore exit code | 0                                                                                         |
| Database owner    | `eaos`                                                                                    |
| Alembic head      | `0001_initial_tenancy`                                                                    |
| Tables            | `alembic_version`, `users`, `tenants`, `tenant_memberships`                               |
| Users rows        | 0                                                                                         |
| Tenants rows      | 0                                                                                         |
| Memberships rows  | 0                                                                                         |
| Users schema      | Pre-0002 columns (`id`, `email`, `display_name`, `is_active`, `created_at`, `updated_at`) |

The verification databases were dropped after evidence capture. The original database was not replaced
or restored over.

Raw:

- [backup-precheck.log](evidence/stage-2/backup-precheck.log)
- [restore-verify.log](evidence/stage-2/restore-verify.log)
- [restore-rowcounts.log](evidence/stage-2/restore-rowcounts.log)

## 4. Current Database vs. Backup

After the successful recovery test, the approved migration was applied to the original database:

- current Alembic head: `0002_oidc_identity_columns`
- `users` adds nullable `oidc_issuer` and `oidc_subject`
- unique constraint `uq_users_oidc_identity`
- data row counts remain `0/0/0`

The pre-change dump remains the rollback point for the migration. It is intentionally not overwritten
by the current state.

## 5. Recovery Procedure

To restore the pre-change baseline manually:

1. stop API/Console traffic;
2. keep the current volume for diagnosis;
3. create a fresh database;
4. `pg_restore` the custom dump as `eaos`;
5. verify Alembic `0001_initial_tenancy` and row counts;
6. only then point the application at the restored database.

Do not run this against the live database without an explicit rollback decision.

## 6. Limitations

- This is a logical `pg_dump`, not PITR/WAL archiving.
- The recovery test restores into a database on the same local PostgreSQL cluster, not a separate host.
- The backup predates the approved 0002 migration; restoring it intentionally reverts that schema and
  its grants/role changes.
- No production backup/secret-manager integration is claimed.
- The original DB volume was preserved; no volume deletion or replacement occurred.
