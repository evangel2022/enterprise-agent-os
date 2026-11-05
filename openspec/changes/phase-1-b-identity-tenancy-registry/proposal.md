# Proposal — Phase 1-B Identity, Tenant Isolation & Persistent Agent Registry

**Change ID:** `phase-1-b-identity-tenancy-registry`  
**Date:** 2026-11-05  
**Status:** Proposed — awaiting approval; no implementation started

## Why

Phase 1-A deliberately stopped at a read-only foundation: all Console and Agent APIs are publicly
reachable, the runtime database role is a superuser, RLS is never enforced, and agents are loaded from a
seed manifest instead of persisted records. The platform cannot safely add governance capabilities on
top of unverified identity or tenant boundaries.

Phase 1-B establishes the minimum enterprise trust boundary before any runtime work: verified OIDC
identity, server-enforced tenant membership, a non-bypassable PostgreSQL application role, and a
tenant-scoped persistent Agent Registry.

## What Changes

- Add a pinned Keycloak service and reproducible realm/client configuration to Docker Compose.
- **BREAKING:** require a valid OIDC bearer token for every non-health API route.
- Add a frontend Authorization Code + PKCE flow, login/callback/logout, route protection, user menu,
  and session-expiry handling.
- Map verified `(issuer, subject)` identities to local `users`; no email-based account linking and no
  unconditional just-in-time user creation.
- **BREAKING:** replace the reserved tenant header parser with server-validated tenant access; the
  client-selected `X-Tenant-ID` is only a requested tenant and never proof of membership.
- Add `viewer`, `developer`, `admin`, and `owner` tenant capabilities, migrating legacy `member`
  semantics to `developer`.
- **BREAKING:** split database credentials into a migration/bootstrap role and a least-privilege
  application runtime role with no superuser, BYPASSRLS, ownership, or DDL rights.
- Replace the Phase 1-A membership RLS policy with a non-recursive self-membership policy, add
  tenant-scoped RLS on `tenants` and `agents`, and use transaction-local context via parameterized
  `set_config(..., true)`.
- **BREAKING:** remove the read-only seed manifest and replace it with persisted, tenant-scoped Agent
  CRUD, pagination, filtering, lifecycle transitions, tenant-unique slugs, and role authorization.
- **BREAKING:** change the Agents API response shape from a seed projection to a paginated persistent
  registry with UUID IDs and new lifecycle values.
- Update Overview to use real persisted aggregate counts rather than seed-derived statistics.
- Add real Keycloak, PostgreSQL application-role, RLS, pool-reuse, and Agent Registry tests to local
  workflows and CI.
- Update Compose, environment templates, bootstrap scripts, API documentation, architecture, README,
  development guide, OpenSpec archive flow, and security verification documentation.

## Capabilities

### New Capabilities

- `identity-authentication`: verified OIDC authentication, JWKS caching/rotation, local principal
  mapping, Console login/session lifecycle, and authentication error behavior.
- `tenant-isolation`: server-verified tenant membership, tenant roles, transaction-bound tenant
  context, least-privilege database roles, and PostgreSQL RLS enforcement across read/write paths and
  pooled connections.
- `agent-registry`: persistent tenant-scoped agents, lifecycle, slug uniqueness, configuration
  validation, pagination/filtering, role authorization, and Console registry management.

### Modified Capabilities

- None. Phase 1-A files are frozen and will not be edited in this change. The existing
  `phase-1-a-foundation` spec is treated as a historical phase baseline; the new durable capabilities
  above define current Phase 1-B behavior. Supersession is documented in the audit/design so that no
  pre-existing spec file is overwritten or deleted.

## Impact

### Code and APIs

- Backend: settings, JWT validation, auth/tenant dependencies, error mapping, user/membership
  repositories, Agent repository/service/schemas/routes, health/readiness extension, CORS.
- Frontend: auth provider, router guards, login/callback/logout/no-access pages, user and tenant menu,
  API client bearer/tenant headers, Agent list/detail/create/edit/status/delete flows, query-cache
  isolation, and removal of seed-specific UI.
- Shared API client: new `/me`, Agent CRUD/summary/pagination schemas; extended HTTP methods and auth
  context.
- Deleted code paths: `backend/app/data/agents.json`, `AgentCatalogService`, read-only seed tests and
  seed UI labels/notices.

### Data and infrastructure

- New/updated migrations for OIDC identity mapping, membership roles, persistent Agents, RLS policies,
  grants, and indexes.
- New Keycloak + dedicated PostgreSQL identity database services; new app runtime role and migration
  role separation.
- Keycloak realm import, dev-only identity provisioning, generated local secrets, and role bootstrap.

### Breaking / operational changes

- Existing unauthenticated API clients must authenticate and select a verified tenant.
- API consumers must migrate from seed-shaped Agent responses to the paginated registry contract.
- Existing local `.env` and database volumes require an additive, non-destructive role/bootstrap upgrade
  path; migrations never run as the application role.
- Existing development databases must be preserved and upgraded, not dropped as part of normal startup.

## Out of Scope

Agent Runtime, multi-agent orchestration, LangGraph, MCP Gateway, real external tool execution, OPA
Policy Center, approval engine, runs/traces, audit evidence chain, OpenTelemetry, FinOps, and
Kubernetes. This phase also does not implement production tenant/user self-service provisioning or a
production Keycloak hosting/TLS deployment model.

## Confirmation Gates

Implementation must not start until the user confirms the architecture and the decisions listed in
`design.md` and `tasks.md`, including:

1. Keycloak + dedicated Keycloak PostgreSQL topology and pinned version.
2. No JIT local-user creation; unknown OIDC subjects fail closed.
3. Tenant header as selection only, with server-side membership validation.
4. Database app-role isolation and RLS policy design.
5. Agent Registry contract, lifecycle transition matrix, and role permission matrix.
6. Deferral of an immutable `agent_versions` table to Phase 1-C.
7. Real-service integration/E2E strategy for OIDC, RLS, and pool-reuse proof.
