# ADR-0006: Real-stack testing and verification evidence

- **Status:** Accepted
- **Date:** 2026-11-05
- **Phase:** 1-A

## Context

The deliverable must prove that health checks and migrations are real, not hard-coded or mocked. Unit
tests alone cannot prove that the PostgreSQL migration applies or that the Compose topology is
healthy. Conversely, making every unit test depend on Docker would slow development and make CI
brittle.

## Decision

Use layered verification:

1. **pytest unit/repository tests** — fast, deterministic, in-memory SQLite for repositories and
   dependency overrides for health signaling. These never masquerade as the production database.
2. **Live migration check** — Alembic runs against real PostgreSQL 16 in Docker; table, constraint,
   index, and RLS policy presence are inspected directly.
3. **Live readiness check** — FastAPI probes real PostgreSQL, Redis, and OPA; the exact response is
   recorded in `docs/VERIFICATION.md`.
4. **Vitest** — pure filter/URL logic, typed client contract parsing, shared UI states, and
   interactive page flows using seeded TanStack Query data.
5. **Playwright** — real Vite + Uvicorn + Docker dependencies with Playwright-managed web servers.
6. **Screenshots** — generated from the running UI by Playwright into `docs/screenshots`.

CI runs the same layers. E2E depends on real Compose services and real migrations.

## Consequences

**Positive**

- Security/health/migration claims have observable evidence.
- Unit tests remain fast and stable.
- The frontend cannot pass E2E using a frontend mock.
- CI catches dependency integration failures.

**Negative**

- E2E requires Docker and is slower.
- Local SQLite tests do not exercise PostgreSQL-specific RLS syntax.
- Registry/network restrictions can block image pulls and therefore E2E; this must be reported, not
  worked around with fake services.

## Alternatives considered

- Only mocked tests: rejected explicitly by the requirements.
- Only E2E: too slow and weak for error-path coverage.
- Use Testcontainers for every pytest: better isolation, but out of Phase 1-A time/complexity budget.
