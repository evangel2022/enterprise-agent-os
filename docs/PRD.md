# Product Requirements Document — Phase 1-A

**Product:** Enterprise Agent OS  
**Phase:** 1-A — engineering foundation and Console v1  
**Date:** 2026-11-05  
**Status:** Delivered baseline; production identity explicitly deferred

## 1. Problem

Enterprises need an internal operating surface for agents that keeps identity, policy, tool access,
execution, approvals, and audit evidence governable. Building those features without a trustworthy
foundation produces demos that cannot be secured or extended.

Phase 1-A addresses the foundation problem only:

- a coherent, attractive Console that can carry the governance product;
- a typed API boundary with honest health and error semantics;
- a tenancy-aware persistence foundation; and
- a local stack that runs real dependencies, not mocked ones.

## 2. Goals

1. Deliver a runnable monorepo with clear frontend, backend, shared-package, infrastructure, test, and
   documentation boundaries.
2. Establish a consistent Apple macOS-inspired white design system, responsive across desktop and
   mobile, with keyboard-accessible primitives.
3. Implement Overview, Agents, and Agent Detail as real, shared components with loading, empty, and
   error states.
4. Expose actual liveness/readiness endpoints and prove PostgreSQL, Redis, and OPA availability.
5. Create only the minimum tenancy schema with UUID keys, timestamps, and a reserved PostgreSQL RLS
   design.
6. Make every out-of-scope surface visibly and unambiguously marked as not implemented.
7. Require reproducible dependency locking, linting, type checking, unit tests, an E2E flow, and CI.

## 3. Non-goals

- Agent registration, lifecycle management, or runtime execution.
- MCP gateway, connector credentials, or tool execution.
- OPA policy authoring, simulation, decision evaluation, or bindings.
- Approval request processing.
- Multi-agent orchestration.
- Audit evidence chain or export.
- Keycloak/OIDC authentication, user administration, or tenant provisioning.
- Kubernetes deployment manifests.

## 4. Users

| Persona                      | Need in Phase 1-A                                                             |
| ---------------------------- | ----------------------------------------------------------------------------- |
| Platform engineer            | Validate the repository, API contract, migrations, and local development loop |
| Security architect           | Inspect tenancy and API boundaries; confirm no fake auth or admin path exists |
| Product/design reviewer      | Evaluate the Console hierarchy, visual language, and responsive behavior      |
| Governance operator (future) | Navigate the shell and understand what is currently available versus planned  |

## 5. Functional requirements

### FR-1 Console shell

- Persistent desktop sidebar with grouped navigation.
- Responsive mobile drawer using a Radix dialog with focus trapping and Escape handling.
- Top bar with current context, live API readiness, environment, and explicit “No auth” indicator.
- Skip-to-content link, semantic headings, keyboard focus styling.
- Light-only design; no large gradients, glassmorphism, or black technology styling.

### FR-2 Overview

- Show current readiness from live dependency probes.
- Show agent seed statistics derived from the API, not hard-coded UI counts.
- Show a status distribution chart using Recharts.
- Expose recent seed records and their status/risk.
- Show release boundaries and explicitly deferred capabilities.
- Provide refresh and navigation interactions.

### FR-3 Agents

- Read records from `GET /api/v1/agents`.
- Search by name, summary, owner, tags, or declared tool name.
- Filter by reference state and risk.
- Preserve filter state in the URL (`q`, `status`, `risk`) and support browser back/forward.
- Show loading, empty, filtered-empty, and error states.
- Provide clear read-only/seed labelling.
- Disable “New agent” with an explanation; do not expose fake registration.

### FR-4 Agent Detail

- Read a record from `GET /api/v1/agents/{id}`.
- Show summary, owner, version, registration/review dates, tags, and record access.
- Show declared tools and explicitly note they are not connected.
- Provide Overview, Declared tools, and Governance tabs.
- Provide copy-record-ID interaction with visible failure handling.
- Disable Run with an explanatory tooltip.
- Return a structured not-found state for unknown records.

### FR-5 Deliberately unimplemented modules

Tools & MCP, Policies, Runs & Traces, Approvals, and Audit must:

- render a structured page;
- display a visible `Not implemented` status;
- describe planned capabilities for the named future phase;
- show no invented metrics, records, or action results; and
- link back to real foundation areas.

### FR-6 Settings

- localStorage-backed UI preferences for reduced motion and sidebar collapse.
- Reset preferences through an accessible confirmation dialog.
- Display live API environment/version/readiness.
- State authentication and tenancy limitations truthfully.
- Do not expose infrastructure secrets.

### FR-7 API

- `GET /api/v1/health` returns liveness only.
- `GET /api/v1/health/ready` actively probes PostgreSQL (`SELECT 1`), Redis (`PING`), and OPA
  (`/health`), with bounded timeouts; returns 503 if any fails.
- Unified success/error envelopes include request ID and UTC timestamp.
- Validation errors are normalized and never echo raw input.
- Unknown routes and application exceptions use the same error envelope.
- Request ID is echoed in `X-Request-ID`; unsafe supplied IDs are replaced.
- API responses include security headers and no-store caching.

### FR-8 Persistence

- Initial migration creates only `tenants`, `users`, and `tenant_memberships`.
- Every domain table has a UUID primary key, `created_at`, and `updated_at`.
- Foreign keys cascade on tenant/user deletion.
- Membership is unique per `(tenant_id, user_id)` and role is constrained.
- RLS is enabled and forced on `tenant_memberships` with an `eaos.tenant_id` policy.
- No default tenant, admin user, or password is seeded.

### FR-9 Local infrastructure

- Docker Compose provides PostgreSQL 16, Redis 7.4, and OPA 1.22.0.
- Each dependency has a real health check and persistent volume where appropriate.
- API and Console can optionally run as containers under the `app` profile.
- No Kubernetes configuration is introduced.

### FR-10 Engineering quality

- ESLint and Prettier with no warnings.
- TypeScript `strict` and `noUncheckedIndexedAccess`.
- Ruff check and format.
- pytest, Vitest, and Playwright.
- Pinned dependency locks and GitHub Actions CI.
- No business logic in route handlers beyond HTTP translation.
- No silent exception swallowing.

## 6. UX and visual requirements

- Canvas `#F5F5F7`; white cards; border `#E5E5EA`; primary text `#1D1D1F`; secondary `#6E6E73`.
- Primary interactive color `#0071E3`.
- Radius 10–16 px, hairline borders, restrained shadows, tabular numerals.
- System/SF Pro font stack with careful tracking.
- Shared `PageHeader`, `StatCard`, `DataTable`, `StatusBadge`, `EmptyState`, `LoadingState`,
  `ErrorState`, `ConfirmDialog`, and layout components.
- No large gradients, dark sci-fi surfaces, or glass effects.

## 7. Success criteria

| Criterion                                 | Evidence                                        |
| ----------------------------------------- | ----------------------------------------------- |
| App runs locally from documented commands | `docs/VERIFICATION.md`, screenshots             |
| API responds with unified contracts       | live curl results and pytest                    |
| Dependencies are real                     | Docker health checks and `/health/ready` checks |
| Migration applies                         | Alembic output and PostgreSQL introspection     |
| UI is interactive where promised          | Vitest and Playwright flows                     |
| Unimplemented work is honest              | Placeholder pages and disabled controls         |
| Security has no backdoor                  | No auth routes, no seeds, no committed password |
| Quality gates execute                     | Lint/type/test/build results and CI workflow    |

## 8. Phase 1-B candidate scope

1. Keycloak/OIDC authentication and trusted tenant claims.
2. Dedicated non-superuser application role and enforced RLS transaction binding.
3. Agent registry persistence, registration, lifecycle, and ownership.
4. MCP server/tool registry and gateway authorization path.
5. OPA policy lifecycle with simulation and binding.
6. Approval engine and human decision recording.
7. Replace seed inventory with persisted records and remove this temporary boundary.
8. Begin OpenTelemetry spans for runtime and API.

Phase 1-C: run history, distributed traces, immutable audit evidence and exports.

## 9. Constraints and assumptions

- Private deployment, single region for Phase 1-A.
- Local development targets Windows PowerShell first; CI runs on Linux.
- Browser support targets current evergreen Chromium, Firefox, and Safari.
- Phase 1-A is not suitable for production exposure.
- The workspace is not licensed for redistribution in this exercise.
