# ADR-0008: Tenant Isolation, Database Roles, and RLS

- **Status:** Accepted — Stage 4 tenant RLS, UoW, RBAC, and runtime-role guard implemented;
  Agent RLS remains future work
- **Date:** 2026-11-05
- **Phase:** 1-B
- **Related:** [Phase 1-B audit](../PHASE-1B-AUDIT.md), [ADR-0007](0007-oidc-identity.md),
  [ADR-0010](0010-membership-resolver.md), [ADR-0011](0011-rbac.md),
  [ADR-0012](0012-membership-lifecycle.md), [ADR-0013](0013-tenant-selection.md),
  OpenSpec change `phase-1-b-identity-tenancy-registry`

## Context

Phase 1-A reserved tenant context and a PostgreSQL RLS policy, but live audit establishes the
limitations precisely:

- the API, Alembic, and the database owner are all `eaos`;
- `eaos` is a superuser and has `BYPASSRLS`;
- `eaos` owns every application table;
- only `tenant_memberships` has RLS;
- its sole `ALL` policy depends on `eaos.tenant_id`, which current application code never sets;
- `tenants` and `users` have no RLS;
- the existing `X-Tenant-ID` parser returns an unverified UUID and is not used by any route;
- the API container currently runs migrations using the same credential as runtime.

Row-level security is therefore not an effective authorization control today. Trusting a
client-submitted tenant ID would turn the header into an authorization bypass.

## Decision

### Global identity directory and Identity Repository boundary

The `users` table is a **global identity directory**, not a tenant-owned resource:

- the only canonical federated identity key is the unique pair `(oidc_issuer, oidc_subject)`;
- authentication resolves users only by that exact pair — never by email, username, or partial claims;
- email is never used for account linking;
- there is no just-in-time (JIT) user creation: an unknown or inactive OIDC subject is rejected with
  HTTP 403;
- identity resolution is isolated behind an `IdentityRepository` boundary with the minimum required
  read operation; tenant business services do not perform ad-hoc user lookups;
- no ordinary business endpoint may list, search, or retrieve arbitrary users;
- `/me` returns only the authenticated principal's minimal local identity fields and no user directory;
  tenant memberships are resolved only through the server-side tenant context path;
- ordinary business responses must not expose email addresses, OIDC issuer, OIDC subject, or raw
  token claims; agent responses expose only the minimum creator/actor display fields needed by the UI;
- the app role receives `SELECT` on `users` only for authentication and display-field joins; no user
  directory API exists in Phase 1-B;
- production user provisioning remains an explicit out-of-band operational process; the application
  never creates a local identity to make an unknown token succeed.

`users` is not placed under tenant RLS because identity must be resolved before a local user or tenant
context exists. This is an explicit residual-risk boundary, mitigated by least-privilege database
grants, no public user API, response minimisation, and focused negative tests. It must not be described
as tenant-isolated.

### Database roles and credential separation

Introduce at least two operational database identities:

1. **Bootstrap/migration role — existing `eaos`**
   - used only for schema management, role/bootstrap provisioning, test fixtures, and emergency
     database administration;
   - may remain a superuser in local development, but is never given to the API runtime;
   - owns the application schema/tables;
   - is not exposed through the browser or API container environment.

2. **Application runtime role — new `eaos_app`**
   - `LOGIN`;
   - `NOSUPERUSER`;
   - `NOBYPASSRLS`;
   - `NOCREATEDB`, `NOCREATEROLE`;
   - is not a member of `eaos` and cannot `SET ROLE` to it;
   - must not own tables or the database;
   - has no DDL rights;
   - receives only the least privileges needed at runtime:
     - `SELECT` on `users`, `tenants`, and `tenant_memberships`;
     - `SELECT`, `INSERT`, `UPDATE` on `agents`;
     - `SELECT` and `INSERT` on `agent_lifecycle_events`; no `UPDATE`/`DELETE` on the event journal;
     - no rights on `alembic_version`;
     - `USAGE` on schema `public`.

Role provisioning must be idempotent, must not contain passwords in SQL files, and must support both a
fresh Compose volume and the existing Phase 1-A volume without dropping data. New local passwords are
generated into `.env`; production deployment must use its secret manager.

Migrations must run as the bootstrap/migration role. The API runtime container must not have migration
credentials and must not auto-run Alembic at startup. A separate migration step/service runs before the
API, and API readiness only starts after that step succeeds.

### Tenant context and membership resolution

- The OIDC token is the only source of user identity. The client never supplies `user_id`.
- `X-Tenant-ID` is only a **requested tenant selector**; it is not authorization evidence.
- The request flow for a tenant-scoped route is:

```text
verify token
  → resolve local user by (issuer, subject)
  → open one database transaction with the app role
  → set eaos.user_id transaction-locally
  → query the current user's membership for the requested tenant
  → verify tenant is active and the member's role
  → set eaos.tenant_id transaction-locally
  → execute tenant-scoped work
  → commit/rollback the same transaction
  → connection returns to the pool with no GUC context
```

- Use parameterized SQL:
  `SELECT set_config('eaos.user_id', :user_id, true)` and
  `SELECT set_config('eaos.tenant_id', :tenant_id, true)`.
- The application must bind both GUCs. Setting the tenant GUC alone is insufficient for agent access.
- Never use plain session-level `SET`, and never interpolate UUIDs into SQL text.
- Transaction-final rollback/commit automatically clears `set_config(..., is_local=true)` values.
  The session/transaction owner must explicitly handle exceptions so a failed request cannot return a
  connection with an open tenant transaction.
- A missing or malformed tenant selection on a tenant-scoped route is rejected (`400`); a valid but
  unverified tenant is denied (`403`).
- An agent belonging to another tenant is invisible under RLS and therefore returns `404`.
- Cross-tenant resource access must not rely on application `WHERE tenant_id = ...` filtering alone.

### GUC/RLS trust boundary

The `eaos.user_id` and `eaos.tenant_id` values are set by the application after OIDC verification and
membership validation. PostgreSQL RLS trusts those transaction-local values. If an application
credential or arbitrary SQL execution capability is compromised, an attacker may be able to set a
different user/tenant pair, including a real pair from another tenant.

Therefore this design **must not claim to resist arbitrary application-layer compromise**. It provides:

- protection against missing query predicates, coding errors, and accidental cross-tenant access;
- a database-level default-deny boundary for absent/incorrect context;
- defense-in-depth alongside service-level membership and role checks;
- protection of data-at-rest boundaries only to the degree that API and database credentials remain
  uncompromised.

Protecting the GUC-setting code, secrets, network access, database credential scope, and application
deployments remains a separate critical control.

### Tenant role model

The only valid membership roles are `owner`, `admin`, `operator`, `auditor`, and `viewer`. The
earlier role model is superseded by [ADR-0011](0011-rbac.md). Legacy `member` rows are migrated
to `operator`.

The exact permission matrix is maintained in ADR-0011 and in `backend/app/core/rbac.py`; the ADR-0011
matrix is authoritative. RBAC is enforced after the verified TenantContext and before business side
effects. It does not replace RLS.

### Runtime database role startup guard

The API runtime defaults to `eaos_app` and uses separate `APP_DB_USER`/`APP_DB_PASSWORD` settings from
the migration-only `POSTGRES_USER`/`POSTGRES_PASSWORD`. Before accepting requests, the application
queries the live PostgreSQL catalog and fails startup unless the actual session/current role is the
configured app role, is not SUPERUSER/BYPASSRLS, owns no public tables or the database, has no role
memberships (including `SET ROLE eaos` ability), has the approved column grants, has no table-level
SELECT or write grants on protected tables, and cannot create schema objects.

The check is read-only and does not create roles or modify grants. Unit tests may replace the function
with a test stub because they use SQLite; the dedicated runtime-role integration suite exercises the
real function against real `eaos_app`, `eaos`, and negative test roles.

### Implemented tenant/membership RLS

Migration `0005_tenant_rls_grants` implements:

- `tenant_memberships_self_select` — user GUC-scoped SELECT;
- restrictive membership INSERT/UPDATE/DELETE denial;
- `tenants_self_membership_select` — active tenant plus active membership for the user GUC;
- restrictive tenant INSERT/UPDATE/DELETE denial;
- RLS `ENABLE` + `FORCE` on both tables;
- no app table-level SELECT; only the approved column grants;
- removal of the old `tenant_memberships_tenant_isolation` policy.

The actual policy definitions are authoritative in
`backend/migrations/versions/20261105_0005_tenant_rls_grants.py` and the live catalog. This ADR does
not duplicate the SQL as a second source of truth.

Agent RLS remains future Stage 5 work; no Agent table exists in Stage 4.

### Future Agent RLS

No Agent or lifecycle-event table exists in Stage 4. Stage 5 must require both the verified tenant GUC
and a current-user active membership for every Agent row, with append-only lifecycle history and
least-privilege grants. It must not reuse a tenant-GUC-only predicate.

Any future Agent policy must preserve the documented GUC trust-boundary limitation: a compromised
runtime role can set custom GUCs, so RLS is defense-in-depth rather than absolute isolation.

`users` remains without RLS because it is a global identity directory, not a tenant-owned resource. It
is never exposed through a list/lookup API; the app role receives only the approved identity columns.
There is no user-directory management API in Phase 1-B. This residual risk is documented rather than
described as tenant-isolated.

### Default deny and disabled routes

- No route may set a tenant from a header, request body, JWT custom claim, or query parameter.
- Until the tenant dependency has validated membership, no tenant-scoped query may run.
- Until OIDC validation succeeds, no protected query may run.
- Health endpoints remain public by design.
- The application must fail closed if OIDC/JWKS or the database is unavailable; it must not fall back to
  tenantless access.

### Required real-database and negative tests

Every security claim below must be executed against PostgreSQL 16 using `eaos_app`, not mocks and not
only the migration role:

1. `eaos_app` is not superuser, not `BYPASSRLS`, not table owner, and cannot disable RLS.
2. Tenant A can read, insert, update, and archive its own eligible agents.
3. Tenant A cannot read, update, archive, or restore Tenant B agents.
4. **Wrong tenant GUC:** with user A set and a tenant B (or nonexistent) tenant GUC, agent queries return
   no rows and writes are rejected.
5. **Missing user GUC:** with a valid tenant GUC but no `eaos.user_id`, agent rows are invisible and
   writes are rejected.
6. **Missing tenant GUC:** with a valid `eaos.user_id` but no tenant GUC, agent rows are invisible and
   writes are rejected.
7. **Wrong user/tenant combination:** with user A and tenant B GUCs (without membership), even a
   correctly tenant-scoped query returns no agent rows and cannot write.
8. Tenant A can list only its own membership rows; Tenant B rows are hidden. With no user context,
   no membership rows are returned.
9. A `pool_size=1` sequence A → no context → B proves no GUC survives commit.
10. A deliberately failed transaction followed by a B query proves rollback clears both GUCs.
11. Concurrent requests for tenant A and tenant B on a shared small pool cannot observe each other's
    rows or context.
12. Direct SQL as `eaos_app` cannot modify `tenant_memberships`, `tenants`, or `users`, and cannot
    update/delete lifecycle events.
13. `/me` returns only the current user's memberships and tenant names.
14. No ordinary API route lists users, exposes another user's email, exposes OIDC issuer/subject, or
    returns raw token claims.
15. The application API performs RBAC checks for Owner/Admin/Operator/Auditor/Viewer operations after
    membership verification.
16. An application-role session that deliberately sets a consistent foreign `(user, tenant)` pair can
    access that tenant's rows; this confirms the documented GUC trust boundary and must be reported as
    a residual risk, not misrepresented as prevention of arbitrary application compromise.

## Migration Plan

1. Preflight: record current role attributes, schema ownership, and migration head.
2. Add environment fields for `eaos_app` credentials and Keycloak secrets; preserve existing `.env`.
3. Create `eaos_app` idempotently through admin/bootstrap SQL; do not modify existing table ownership.
4. Move migration execution out of the API runtime; add a migration service/script using the bootstrap
   role.
5. Add new identity and registry migrations. They create/alter tables as the bootstrap role, grant only
   required DML/SELECT to `eaos_app`, install RLS, and replace the old membership policy.
6. Switch API runtime to `eaos_app`; verify `/health/ready` and authenticated APIs.
7. Run all RLS, pool, and role tests against the actual app role.
8. Rollback procedure: stop API, revert application version, run Alembic downgrade as bootstrap role;
   do not drop the volume. Keep the app role for diagnosis or remove it with explicit administrative
   approval.

## Consequences

**Positive**

- RLS becomes effective for API database traffic.
- Database credentials no longer grant migration/administration powers to the online API.
- The membership self-policy enables `/me` without recursion or a superuser escape hatch.
- Agent RLS verifies both tenant context and current-user membership, so tenant-only or mismatched
  context is denied.
- Cross-tenant operations fail closed even if application filtering is forgotten.
- Context is transaction-scoped, reducing pool-contamination risk.
- Global identity lookup has a single repository boundary and cannot be used to discover users or leak
  unnecessary identity fields through ordinary business APIs.

**Negative / residual risk**

- Two database credentials and a migration step add operational complexity.
- The app can set custom GUCs itself; a compromised app credential or arbitrary SQL execution capability
  can set a different valid user/tenant pair. RLS is defense-in-depth, not a replacement for API
  security controls or secret protection, and this design cannot defend against arbitrary application
  compromise. A consistent foreign pair is a documented residual risk.
- `users` has no RLS; no API exposes it, but it must remain behind the Identity Repository and out of
  ordinary response paths.
- Membership administration remains restricted/out of scope; RLS policy extensibility must be designed
  before admin member management is added.
- Existing `.env` files and local volumes need an explicit non-destructive upgrade, not a fresh
  bootstrap only.
- More complex RLS policies introduce query overhead; indexes on `tenant_memberships(user_id, tenant_id)`
  and tenant-scoped agent columns are required.

## Alternatives considered

- Keep the `eaos` superuser as the API role: rejected; RLS cannot protect it.
- Rely only on `WHERE tenant_id = :tenant` filtering: rejected; a single missing predicate leaks data.
- Store tenant GUC at session scope: rejected; pooled connections can leak context.
- Trust the client `X-Tenant-ID` header directly: rejected; it is not identity proof.
- Use only a single RLS policy on memberships with `tenant_id = GUC`: rejected; `/me` cannot bootstrap
  membership and future admin checks risk recursive policy design.
- Use tenant-only RLS on agents: rejected; a valid tenant GUC with the wrong user GUC would expose rows
  and would not satisfy the required wrong user/tenant negative test.
- Add RLS to `users` with a self-reference before identity is resolved: rejected for Phase 1-B because
  it would require a separate privileged resolver; users are not tenant-scoped and there is no user
  directory API.
- Perform user lookups directly in route handlers or by email: rejected; identity access must stay
  behind the Identity Repository and use only `(issuer, subject)`.
