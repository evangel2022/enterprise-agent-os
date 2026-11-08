# ADR-0012: Membership Lifecycle

- **Status:** Accepted — implemented in Stage 4.1/4.2
- **Date:** 2026-11-05
- **Phase:** 1-B
- **Related:** [ADR-0008](0008-tenant-isolation-and-rls.md), [ADR-0010](0010-membership-resolver.md),
  [ADR-0011](0011-rbac.md), OpenSpec change `phase-1-b-identity-tenancy-registry`

## Context

A tenant membership must preserve authorization history. Deleting a membership row would erase the
evidence that a user was once authorized, and a full `(tenant_id,user_id)` unique constraint would
prevent a legitimate reauthorization after revocation.

## Decision

Membership status is exactly `active`, `suspended`, or `revoked`.

- `active`: eligible for tenant resolution.
- `suspended`: preserved but not eligible.
- `revoked`: preserved with `revoked_at` non-null; `revoked_by` may record the actor when available.

Constraints:

- `status IN ('active','suspended','revoked')`.
- Revoked rows require `revoked_at`; non-revoked rows require null `revoked_at` and `revoked_by`.
- A partial unique index enforces `(tenant_id,user_id)` uniqueness only where
  `status <> 'revoked'`.
- `tenant_id`, `user_id`, and `revoked_by` foreign keys use `ON DELETE RESTRICT`.
- Legacy `member` rows are converted to `operator` during the migration.
- The migration downgrade refuses if any membership row exists; history is not silently dropped.
- Reauthorizing a previously revoked user inserts a new active row; the revoked row remains.

No Membership INSERT/UPDATE/DELETE API is implemented in Stage 4. Membership changes remain an
out-of-band administrative operation until a future, separately designed, audited transaction is
approved.

## Consequences

- Suspended/revoked memberships fail authorization without deleting history.
- Hard deletion of users/tenants with membership history is restricted.
- Reauthorization is explicit and auditable by row history.
- The migration cannot be downgraded while membership data exists; restore from backup is required.
