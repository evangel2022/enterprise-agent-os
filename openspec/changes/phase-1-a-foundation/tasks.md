# Phase 1-A Tasks

## Foundation

- [x] Create monorepo and workspace boundaries.
- [x] Lock verified frontend and backend dependency sets.
- [x] Preserve pre-existing workspace files.
- [x] Add lint, format, type-check, test, and CI configuration.

## Console

- [x] Build Apple-inspired light design tokens.
- [x] Implement AppShell, Sidebar, Topbar, PageHeader, StatCard, DataTable, StatusBadge, EmptyState, LoadingState, ErrorState, and ConfirmDialog.
- [x] Implement Overview with Recharts and live readiness.
- [x] Implement Agents search/filter/URL state.
- [x] Implement Agent Detail with tools, tabs, copy ID, and read-only boundaries.
- [x] Implement Settings preferences and live environment details.
- [x] Add explicit not-implemented pages for Tools & MCP, Policies, Runs & Traces, Approvals, and Audit.
- [x] Add responsive navigation and keyboard access.

## API

- [x] Add FastAPI entrypoint and middleware.
- [x] Add uniform success/error envelopes and request IDs.
- [x] Add Pydantic Settings with secret handling.
- [x] Add async SQLAlchemy engine and session lifecycle.
- [x] Add health and real readiness probes.
- [x] Add repository interfaces and implementations.
- [x] Add minimal tenancy models, Alembic migration, and RLS reserve.
- [x] Add read-only seed agent API.
- [x] Add backend tests.

## Infrastructure

- [x] Add PostgreSQL, Redis, and OPA Compose services with health checks.
- [x] Add optional API and Console container profile.
- [x] Add local scripts and environment template.

## Verification

- [x] Backend Ruff check and format.
- [x] Backend pytest (22 passed).
- [x] Frontend Prettier, ESLint, TypeScript, Vitest, and production build.
- [x] Apply migration to real PostgreSQL 16 and inspect schema.
- [x] Confirm real Redis and OPA health via readiness.
- [x] Verify real degraded readiness when OPA is stopped.
- [x] Run Playwright E2E against real services.
- [x] Capture Console screenshots from the running application.
- [x] Record actual results in `docs/VERIFICATION.md`.

## Explicitly out of scope

- Authentication/OIDC/Keycloak.
- Agent runtime and multi-agent orchestration.
- MCP gateway and tool execution.
- OPA policy center.
- Approval engine.
- Audit evidence chain.
- MinIO, OpenTelemetry, Kubernetes.
