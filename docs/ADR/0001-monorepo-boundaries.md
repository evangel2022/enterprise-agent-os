# ADR-0001: Monorepo boundaries and deployable API wrapper

- **Status:** Accepted
- **Date:** 2026-11-05
- **Phase:** 1-A

## Context

The requested layout places both a Console and API under `apps/`, while also requiring a backend
package containing FastAPI code, migrations, and tests. Python projects conventionally keep these in
one project root; duplicating implementation between `apps/api` and `backend` would create drift.

## Decision

- JavaScript/TypeScript packages use a pnpm workspace: `apps/console`, `packages/ui`,
  `packages/api-client`.
- The FastAPI implementation, Alembic migrations, and pytest suite live in `backend`.
- `apps/api` is a thin deployment wrapper containing the Dockerfile, entrypoint, and README. It has
  no duplicate application code.
- Backend dependencies are pinned in `backend/uv.lock`; frontend dependencies in `pnpm-lock.yaml`.

## Consequences

**Positive**

- One source of truth for backend code and migrations.
- Clear deployable entrypoints for both Console and API.
- Shared UI and typed API client remain independently importable.
- Docker build context stays at the repository root but installs only needed files.

**Negative**

- The API's implementation path differs from the literal tree in the requirements.
- Developers must know that `apps/api` is a packaging boundary, not a Python source directory.

## Alternatives considered

- Put all Python code under `apps/api`: duplicates or contradicts the required `backend/` tree.
- Drop `apps/api` entirely: avoids the wrapper but weakens the requested monorepo shape.
- Build `apps/api` as a wheel depending on `backend`: unnecessary packaging overhead for Phase 1-A.
