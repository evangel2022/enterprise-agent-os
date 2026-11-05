# ADR-0005: Tenancy schema, reserved RLS, and deferred authentication

- **Status:** Accepted
- **Date:** 2026-11-05
- **Phase:** 1-A

## Context

Phase 1-A must provide the minimum tenancy foundation without creating an insecure identity shortcut.
A user-supplied tenant header or a seeded administrator would be an authentication backdoor and would
bake a false security model into the product.

The requirement asks to reserve PostgreSQL RLS, but RLS behavior depends on the runtime database role
and a trusted tenant setting. Effective isolation cannot be papered over by policy SQL alone.

## Decision

- Initial migration creates only:
  - `tenants`
  - `users`
  - `tenant_memberships`
- All use UUID primary keys and timezone-aware `created_at`/`updated_at`.
- Membership is unique per tenant/user with role constraints and cascading FKs.
- No default tenant, user, membership, or credential is inserted.
- No authentication API, login route, session, development user, or admin path is created.
- Tenant context parsing exists as a reserved dependency, explicitly without inferring a user.
- `tenant_memberships` enables and forces RLS with a policy bound to
  `current_setting('eaos.tenant_id', true)`.
- Repository and tenancy-service code are present and tested at the unit/repository layer but are not
  exposed through unauthenticated HTTP.
- Phase 1-B must split migrations from runtime roles and set the tenant GUC from a verified OIDC claim.

## Consequences

**Positive**

- No insecure auth shortcut exists to remove later.
- The schema matches the Phase 1-A scope.
- Future tenant filtering has an explicit database-level design and tests for the domain rules.
- Local superuser behavior is documented rather than misrepresented as enforced isolation.

**Negative**

- No usable tenant-scoped API yet.
- RLS policy is not an effective security control until the runtime role split and auth integration.
- Phase 1-B must migrate/deploy both identity and database role changes.

## Alternatives considered

- Trust `X-Tenant-ID`: rejected; it is caller-controlled, not identity proof.
- Seed a default admin: rejected explicitly by the requirements.
- Skip RLS until auth: rejected because the requirement asks to reserve the design.
- Claim full multi-tenancy based on table columns: rejected as misleading.
