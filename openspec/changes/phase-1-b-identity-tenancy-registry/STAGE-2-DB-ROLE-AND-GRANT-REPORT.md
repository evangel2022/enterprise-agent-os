# Stage 2 — Database Role and Grant Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Result:** **PASS for role, ownership, users column grants, and real PostgreSQL negative tests**
- **Important boundary:** The API container was **not** switched to `eaos_app`; the existing API image
  could not be rebuilt because Docker dependency downloads stalled. The runtime switch remains pending.

## 1. Actual Schema and Approved Migration

The actual Phase 1-A `users` table initially had:

```text
id, email, display_name, is_active, created_at, updated_at
```

It had no `oidc_issuer` or `oidc_subject`. The project owner approved a minimal Stage 2 prerequisite
migration before any grants were created.

Migration `0002_oidc_identity_columns`:

- adds nullable `oidc_issuer varchar(255)`;
- adds nullable `oidc_subject varchar(255)`;
- adds `UNIQUE (oidc_issuer, oidc_subject)` as `uq_users_oidc_identity`;
- has a complete downgrade that drops the constraint and both columns;
- does **not** add login, token validation, JIT provisioning, IdentityRepository code, or seed rows.

Real PostgreSQL verification:

- `alembic upgrade head`: PASS (`0001` → `0002`)
- `alembic downgrade 0001_initial_tenancy`: PASS
- `alembic upgrade head` again: PASS
- final head: `0002_oidc_identity_columns`
- users row count before/after: 0

Raw: [migration-0002.log](evidence/stage-2/migration-0002.log).

## 2. Role Attributes

`eaos_app` was created by `infrastructure/postgres/roles/eaos_app.sql` through the `eaos` bootstrap
role.

| Attribute                | Actual                                |
| ------------------------ | ------------------------------------- |
| LOGIN                    | true                                  |
| SUPERUSER                | false                                 |
| BYPASSRLS                | false                                 |
| CREATEDB                 | false                                 |
| CREATEROLE               | false                                 |
| INHERIT                  | false                                 |
| Database owner           | no (`eaos`)                           |
| Schema owner             | no (`pg_database_owner` for `public`) |
| Application table owner  | no (`eaos`)                           |
| Member of `eaos`         | no                                    |
| Can `SET ROLE eaos`      | denied                                |
| DDL rights               | denied                                |
| `alembic_version` access | denied                                |

Role creation is repeatable; a second bootstrap invocation succeeded without changing existing values.
The expected “not a member of eaos” revocation warning is emitted on repeat; it is not an elevation.

Raw:

- [role-bootstrap.log](evidence/stage-2/role-bootstrap.log)
- [role-idempotency.log](evidence/stage-2/role-idempotency.log)
- [role-inspection.log](evidence/stage-2/role-inspection.log)

## 3. Users Column-Level Grants

`users` deliberately has no table-level `SELECT` for `eaos_app`.

Granted:

```text
SELECT (id, oidc_issuer, oidc_subject, is_active) ON public.users TO eaos_app
```

Not granted:

- `email`
- `display_name`
- `created_at`
- `updated_at`
- table-level `SELECT`
- `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`
- any access to `tenants`, `tenant_memberships`, or `alembic_version`

Database/schema access is limited to `CONNECT` and `USAGE` on `public`.

Real metadata result:

| Check                                          | Result |
| ---------------------------------------------- | ------ |
| `has_table_privilege(eaos_app, users, SELECT)` | false  |
| allowed column id                              | true   |
| allowed oidc_issuer                            | true   |
| allowed oidc_subject                           | true   |
| allowed is_active                              | true   |
| restricted email                               | false  |
| restricted display_name                        | false  |
| writes/truncate                                | false  |
| PUBLIC table grants on users                   | none   |
| inherited role path                            | none   |
| default ACL grants                             | none   |

Raw:

- [public-inherited-grants.log](evidence/stage-2/public-inherited-grants.log)
- [final-database-state.log](evidence/stage-2/final-database-state.log)

## 4. Real PostgreSQL Test Results

The verification used `psql` as the actual `eaos_app` role over TCP, not `eaos` and not SQLite. A
temporary user fixture was inserted through `eaos`, read through the allowed columns, then deleted;
final users/tenants/memberships counts are `0/0/0`.

| Test                                                               | Result |
| ------------------------------------------------------------------ | ------ |
| Allowed identity lookup by `(issuer, subject)` returns the fixture | PASS   |
| Read `id`, `oidc_issuer`, `oidc_subject`, `is_active`              | PASS   |
| Read `email`                                                       | denied |
| Read `display_name`                                                | denied |
| `SELECT * FROM users`                                              | denied |
| INSERT users                                                       | denied |
| UPDATE users                                                       | denied |
| DELETE users                                                       | denied |
| TRUNCATE users                                                     | denied |
| INSERT/UPDATE/DELETE/TRUNCATE tenants                              | denied |
| INSERT/UPDATE/DELETE/TRUNCATE tenant_memberships                   | denied |
| Read tenants / memberships / alembic_version                       | denied |
| `SET ROLE eaos`                                                    | denied |
| CREATE TABLE in public                                             | denied |
| ALTER/DROP users                                                   | denied |
| App connection / `SELECT 1`                                        | PASS   |

Full transcript: [db-security-tests.log](evidence/stage-2/db-security-tests.log).

## 5. Security Limitation

Column-level grants restrict which columns a role may read. They do **not** provide row-level identity
isolation for arbitrary SQL against the granted columns. If the application credential is compromised,
the attacker can enumerate the granted columns; the control boundary remains the absence of a
user-directory API, identity repository restrictions, application authorization, and minimal DB
credentials. This report does not claim that a column `GRANT` alone prevents arbitrary enumeration.

## 6. API Runtime Status

The source changes remove Alembic from `apps/api/entrypoint.sh` and add `scripts/migrate.ps1`. The API
Compose environment remains on the existing `eaos` credential because the Docker image rebuild stalled
on large package downloads from the package CDN.

- API runtime switch: **not performed**
- API container with `eaos_app`: **not run/verified**
- Task 2.3b: **pending**
- No production claim is made for the runtime boundary.

The `eaos_app` role itself is fully provisioned and tested for its database grants.
