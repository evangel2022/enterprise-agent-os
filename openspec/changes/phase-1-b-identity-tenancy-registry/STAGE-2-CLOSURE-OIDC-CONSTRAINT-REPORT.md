# Stage 2 Closure — OIDC Identity Constraint Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Result:** **PASS**
- **Scope:** integrity of `users.oidc_issuer` / `users.oidc_subject`; no login or token validation.

## 1. Audit Finding

The existing `0002_oidc_identity_columns` migration created:

- `oidc_issuer VARCHAR(255) NULL`
- `oidc_subject VARCHAR(255) NULL`
- `UNIQUE (oidc_issuer, oidc_subject)`

It did **not** prevent a half-configured mapping where only one field is filled. The unique constraint
also intentionally permits multiple NULL pairs for unprovisioned legacy users.

A separate pre-change backup was created before this integrity fix:

- file: `evidence/stage-2-closure/backup/enterprise_agent_os_pre_0003_20261105T202335.dump`
- size: 10,585 bytes
- SHA-256: `B6C32B2436046907ADC5C3D523FC49BBF720908A4ED8866768DDEFBC11A181FA`
- Alembic head at backup: `0002_oidc_identity_columns`

Raw: [pre-0003-backup-metadata.txt](evidence/stage-2-closure/pre-0003-backup-metadata.txt).

## 2. New Migration

Added `backend/migrations/versions/20261105_0003_oidc_pair_constraint.py`:

- revision id: `0003_oidc_pair_constraint`
- down revision: `0002_oidc_identity_columns`
- upgrade: adds `ck_users_oidc_identity_pair`
- downgrade: drops that constraint
- `0002` was not modified

The check is:

```sql
CHECK (
    (oidc_issuer IS NULL AND oidc_subject IS NULL)
    OR
    (oidc_issuer IS NOT NULL AND oidc_subject IS NOT NULL)
)
```

The model now expresses the same pair rule.

### Initial failure and correction

The first attempted revision ID was longer than the existing `alembic_version.version_num
VARCHAR(32)`, so PostgreSQL rejected the version update with `StringDataRightTruncationError`. The
constraint creation was rolled back and the head remained `0002`. The revision was shortened to
`0003_oidc_pair_constraint`, and the migration was reapplied successfully.

A second naming issue produced a double prefix (`ck_users_ck_users_...`) through Alembic's naming
convention. The migration was corrected during its unaccepted rollback window to use explicit SQL for
`ck_users_oidc_identity_pair`, then downgraded/re-upgraded. The final database has the correct name.

These failures are retained in [migration-0003.log](evidence/stage-2-closure/migration-0003.log).

## 3. Real PostgreSQL Verification

`scripts/verify-oidc-constraint.ps1` ran against the actual PostgreSQL database and asserted:

| Scenario                       | Expected                      | Result              |
| ------------------------------ | ----------------------------- | ------------------- |
| Both issuer and subject NULL   | allowed                       | PASS                |
| Both issuer and subject set    | allowed                       | PASS                |
| Only issuer set                | rejected by pair CHECK        | PASS                |
| Only subject set               | rejected by pair CHECK        | PASS                |
| Duplicate `(issuer, subject)`  | rejected by unique constraint | PASS                |
| Same subject, different issuer | allowed                       | PASS                |
| Same issuer, different subject | allowed                       | PASS                |
| Temporary rows after tests     | none                          | PASS; users count 0 |

Each valid test used `BEGIN … ROLLBACK`; each invalid test was executed in a transaction that was rolled
back on failure. No permanent user row was inserted.

Raw: [oidc-constraint-tests.log](evidence/stage-2-closure/oidc-constraint-tests.log).

## 4. Migration Rollback

| Operation                       | Result                              |
| ------------------------------- | ----------------------------------- |
| Upgrade `0002` → `0003`         | PASS                                |
| Constraint present              | PASS; `ck_users_oidc_identity_pair` |
| Downgrade `0003` → `0002`       | PASS                                |
| Re-upgrade to `0003`            | PASS                                |
| Final head                      | `0003_oidc_pair_constraint`         |
| `eaos_app` users grants changed | no                                  |
| Permanent identity rows         | none                                |

The original pre-`0003` backup remains available. The existing `0002` migration file was not changed.

## 5. Boundary

- This is database integrity only.
- No OIDC login, JWT middleware, IdentityRepository, `/me`, or user provisioning was added.
- The pair check allows both fields NULL for Phase 1-A users; a future IdentityRepository must still
  enforce non-null values for users who authenticate.
- No user email/profile access was added.
