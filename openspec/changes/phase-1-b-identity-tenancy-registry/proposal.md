# Proposal — Phase 1-B Identity, Tenant Isolation & Persistent Agent Registry

**Change ID:** `phase-1-b-identity-tenancy-registry`  
**Date:** 2026-11-05  
**Status:** Stage 2 database/Keycloak infrastructure implemented; remaining application work pending

## Why

Phase 1-A deliberately stopped at a read-only foundation: all Console and Agent APIs are publicly
reachable, the runtime database role is a superuser, RLS is never enforced, and agents are loaded from a
seed manifest instead of persisted records. The platform cannot safely add governance capabilities on
top of unverified identity or tenant boundaries.

Phase 1-B establishes the minimum enterprise trust boundary before any runtime work: verified OIDC
identity, server-enforced tenant membership, a non-bypassable PostgreSQL application role, and a
tenant-scoped persistent Agent Registry.

## What Changes

- Add a pinned Keycloak service and reproducible realm/client configuration to Docker Compose, including
  a test-only realm through which real automated OIDC tests may use Direct Access Grant with isolated
  credentials. The development/public SPA client and production configuration MUST NOT enable Direct
  Access Grant; browser login remains Authorization Code + PKCE only.
- **BREAKING:** require a valid OIDC bearer token for every non-health API route.
- Add a frontend Authorization Code + PKCE flow, login/callback/logout, route protection, user menu,
  and session-expiry handling.
- Map verified `(issuer, subject)` identities to local `users`; no email-based account linking and no
  unconditional just-in-time user creation. `users` is a global identity directory accessed only through
  a dedicated Identity Repository; no business user-directory API or unnecessary email/identity response
  fields are introduced.
- **BREAKING:** replace the reserved tenant header parser with server-validated tenant access; the
  client-selected `X-Tenant-ID` is only a requested tenant and never proof of membership.
- Add `viewer`, `operator`, `auditor`, `admin`, and `owner` tenant capabilities, migrating legacy
  `member` semantics to `operator`.
- **BREAKING:** split database credentials into a migration/bootstrap role and a least-privilege
  application runtime role with no superuser, BYPASSRLS, ownership, or DDL rights.
- Replace the Phase 1-A membership RLS policy with non-recursive policies requiring both verified tenant
  context and current-user membership; add RLS on `tenants`, `agents`, and the append-only lifecycle
  journal; use transaction-local context via parameterized `set_config(..., true)`.
- **BREAKING:** remove the read-only seed manifest and replace it with persisted, tenant-scoped Agent
  management, pagination, filtering, lifecycle transitions, tenant-unique permanent slugs, and role
  authorization.
- Make archive the default delete operation, require a reason and record actor/time/request ID in an
  append-only lifecycle journal; allow Owner/Admin restore to draft. Physical purge is not exposed in
  Phase 1-B and is deferred to a separately approved retention design.
- **BREAKING:** change the Agents API response shape from a seed projection to a paginated persistent
  registry with UUID IDs and new lifecycle values.
- Update Overview to use real persisted aggregate counts rather than seed-derived statistics.
- Add real Keycloak, PostgreSQL application-role, RLS, pool-reuse, archive/restore, and Agent Registry
  tests to local workflows and CI.
- Lock dependency versions and update Compose, environment templates, bootstrap scripts, API
  documentation, architecture, README, development guide, OpenSpec archive flow, and security
  verification documentation.

## Capabilities

### New Capabilities

- `identity-authentication`: verified OIDC authentication, JWKS caching/rotation, local principal
  mapping, Identity Repository privacy boundary, Console login/session lifecycle, and authentication
  error behavior.
- `tenant-isolation`: server-verified tenant membership, tenant roles, transaction-bound tenant
  context, least-privilege database roles, and PostgreSQL RLS enforcement across read/write paths,
  lifecycle records, and pooled connections.
- `agent-registry`: persistent tenant-scoped Agents, archive-first lifecycle and restore, immutable
  operational lifecycle journal, slug uniqueness/reservation, configuration validation,
  pagination/filtering, role authorization, and Console registry management.

### Modified Capabilities

- None. Phase 1-A files are frozen and will not be edited in this change. The existing
  `phase-1-a-foundation` spec is treated as a historical phase baseline; the new durable capabilities
  above define current Phase 1-B behavior. Supersession is documented in the audit/design so that no
  pre-existing spec file is overwritten or deleted.

## Impact

### Code and APIs

- Backend: settings, JWT validation, auth/tenant dependencies, identity repository and error mapping,
  user/membership repositories, Agent repository/service/schemas/routes, archive/restore lifecycle
  journal, health/readiness extension, CORS.
- Frontend: auth provider, router guards, login/callback/logout/no-access pages, user and tenant menu,
  API client bearer/tenant headers, Agent list/detail/create/edit/status/archive/restore flows,
  query-cache isolation, and removal of seed-specific UI.
- Shared API client: new `/me`, Agent CRUD/summary/pagination/archive/restore schemas; extended HTTP
  methods and auth context.
- Deleted code paths: `backend/app/data/agents.json`, `AgentCatalogService`, read-only seed tests and
  seed UI labels/notices.

### Data and infrastructure

- New/updated migrations for OIDC identity mapping, membership roles, persistent Agents, archive
  metadata, append-only lifecycle events, RLS policies, grants, and indexes.
- New Keycloak + dedicated PostgreSQL identity database services; new app runtime role and migration
  role separation.
- Keycloak realm import, test-realm/Direct-Grant isolation, dev-only identity provisioning, generated
  local secrets, and role bootstrap.
- Locked OIDC dependencies are present but unused until implementation; no OIDC behavior exists yet.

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

## Stage 2 Entry Gate

Stage 1 is authenticated/approved for baseline work only. Stage 2 may start only after architecture
review confirms the revised design and the decisions listed in `design.md` and `tasks.md`, including:

1. Keycloak + dedicated Keycloak PostgreSQL topology, pinned version, and resolution of the occupied
   local port 8080 via the approved Keycloak host port 8180.
2. No JIT local-user creation; unknown OIDC subjects fail closed; users remain a global identity
   directory behind Identity Repository boundaries with no user-directory API or identity-data leakage.
3. Tenant header as selection only, with server-side membership validation.
4. Database app-role isolation, transaction-local context, membership-bound RLS, and the documented GUC
   trust boundary.
5. Agent Registry contract, archive/restore lifecycle, append-only lifecycle journal, and role matrix.
6. Deferral of physical purge and immutable `agent_versions` to later phases.
7. Real-service integration/E2E strategy for OIDC, RLS, archive, and pool-reuse proof, including
   Direct Access Grant isolation to a test realm/client.
