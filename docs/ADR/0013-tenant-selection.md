# ADR-0013: Tenant Selection and Request Context

- **Status:** Accepted — implemented in Stage 4.3/4.4; self-scoped discovery added in Stage 6.0
- **Date:** 2026-11-05
- **Phase:** 1-B
- **Related:** [ADR-0008](0008-tenant-isolation-and-rls.md), [ADR-0010](0010-membership-resolver.md),
  [ADR-0011](0011-rbac.md), [ADR-0014](0014-runtime-credential-separation.md), OpenSpec change
  `phase-1-b-identity-tenancy-registry`

## Context

A client may request a tenant, but a header value is not authority. A request needs one coherent
transactional identity/tenant context, and a pooled connection must not retain a previous request's
GUCs.

## Decision

`X-Tenant-ID` is a **requested tenant selector only**.

- Missing `X-Tenant-ID` on a tenant-scoped route: **400**.
- Malformed UUID: **400**.
- Multiple conflicting `X-Tenant-ID` header values: **400**; never choose one arbitrarily.
- No implicit/default tenant.
- No membership, inactive/suspended/revoked membership, unknown tenant, or suspended tenant: **403**.
- Only an active membership in an active tenant can construct a `TenantContext`.
- `TenantContext` is server-owned: user ID from authentication; tenant ID, membership ID, and role from
  the local membership row.
- Permission checks run only after TenantContext construction.
- One request has one UoW, one transaction, and at most one tenant context.
- The UoW rejects user changes and tenant switching.
- `eaos.user_id` is set transaction-locally before MembershipResolver.
- `eaos.tenant_id` is set transaction-locally only after MembershipResolver/Tenant verification and
  before business work.
- Normal exit commits; any exception/cancellation rolls back.
- The session/connection is closed/released with transaction-local GUCs cleared.
- Tenant discovery intentionally does not require a tenant GUC.
- `GET /api/v1/me/tenants` is authenticated but does not require `X-Tenant-ID`; it reads only the
  current user's active memberships in active tenants under existing user-scoped RLS and `eaos_app`
  column grants. It does not construct a tenant context, set `eaos.tenant_id`, or authorize a tenant.
- RLS is the database tenant boundary; RBAC is the in-tenant operation boundary.

Implemented in `backend/app/api/deps.py`, `backend/app/core/uow.py`, Stage 4 context/cross-tenant
suites, and the Stage 6.0 tenant-discovery endpoint/service/tests.

## Consequences

- A forged tenant header cannot establish access.
- A missing/malformed/conflicting selector fails before tenant-scoped work.
- Tenant GUC cannot be established before membership verification.
- Pool reuse and concurrency cannot carry a previous request's identity or tenant.
- A compromised application role that can set arbitrary GUCs remains the documented trust boundary.
