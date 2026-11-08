# ADR-0010: Membership Resolver

- **Status:** Accepted — implemented in Stage 4.3
- **Date:** 2026-11-05
- **Phase:** 1-B
- **Related:** [ADR-0008](0008-tenant-isolation-and-rls.md), [ADR-0012](0012-membership-lifecycle.md),
  [ADR-0013](0013-tenant-selection.md), OpenSpec change `phase-1-b-identity-tenancy-registry`

## Context

A verified OIDC token establishes authentication, but it does not establish that the local user is a
member of a requested tenant. The client-supplied `X-Tenant-ID` is only a selector. The backend must
resolve the selected tenant from the local membership database before any tenant-scoped work.

## Decision

`MembershipResolver` receives:

- the authenticated local principal;
- the request `RequestUnitOfWork`;
- the parsed tenant selector UUID.

It must:

1. query `tenant_memberships` for the current `user_id` and selected `tenant_id`;
2. run that query under the user-scoped RLS policy with `eaos.user_id` already set;
3. not require or set `eaos.tenant_id` during membership discovery;
4. reject no membership, duplicate membership rows, non-active status, and roles outside
   `owner/admin/operator/auditor/viewer`;
5. query the selected tenant under its membership-bound RLS policy and require `status='active'`;
6. construct a server-owned `TenantContext(user_id, tenant_id, membership_id, role)` from the database
   row only.

All denial paths return the same generic 403 `tenant_access_denied`. The resolver never accepts a role,
user ID, or membership ID from the client or from JWT custom claims.

The actual query implementation is in `backend/app/services/membership_resolver.py`; the context type is
in `backend/app/core/tenancy.py`.

## Consequences

- Tenant selection is not authority.
- Membership discovery does not depend on a trusted tenant GUC, avoiding a bootstrap cycle.
- The tenant GUC is set only after the resolver returns successfully.
- A suspended/revoked membership or suspended tenant cannot construct a context.
- The resolver does not authenticate, set tenant GUCs, or enforce RBAC; those remain separate stages.
