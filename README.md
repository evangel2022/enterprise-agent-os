# Enterprise Agent OS

**Phase 1-A: engineering foundation and an Apple-style private-cloud governance Console.**

Enterprise Agent OS is a private-deployment workspace for governing enterprise agents. This
repository is a deliberately bounded Phase 1-A implementation: a real React Console, a real FastAPI
service, real PostgreSQL/Redis/OPA readiness checks, and a clear boundary around everything that is
not built yet.

![Overview](docs/screenshots/overview.png)

Screenshots captured from the running application: [Agents](docs/screenshots/agents.png) ·
[Agent detail](docs/screenshots/agent-detail.png) ·
[Mobile Overview](docs/screenshots/overview-mobile.png). See
[docs/VERIFICATION.md](docs/VERIFICATION.md) for the exact run evidence.

## Current status

| Area                            | Status                  | Notes                                                              |
| ------------------------------- | ----------------------- | ------------------------------------------------------------------ |
| Console shell and design system | Implemented             | Responsive macOS-inspired light interface, Radix/shadcn primitives |
| Overview                        | Implemented             | Live readiness, seed-inventory statistics, Recharts distribution   |
| Agents                          | Implemented (read-only) | Search, filters, URL state, empty/error/loading states             |
| Agent Detail                    | Implemented (read-only) | API-backed record, declared tools, copy ID, tabs                   |
| Settings                        | Partially implemented   | Local UI preferences and live API connection facts                 |
| Tools & MCP                     | Not implemented         | Explicit placeholder; no fabricated catalog                        |
| Policies                        | Not implemented         | OPA runs as infrastructure only                                    |
| Runs & Traces                   | Not implemented         | No runtime or trace store exists                                   |
| Approvals                       | Not implemented         | No approval engine exists                                          |
| Audit                           | Not implemented         | No audit evidence chain exists                                     |
| Authentication                  | Not implemented         | No default admin, no fake login, no development backdoor           |
| PostgreSQL tenancy schema       | Implemented             | `tenants`, `users`, `tenant_memberships`; RLS policy reserved      |
| Docker local stack              | Implemented             | PostgreSQL 16, Redis 7.4, OPA 1.22.0                               |

The Console labels the six agent records as a **read-only Phase 1-A seed inventory**. They are
version-controlled reference data served by the actual FastAPI API; they are not generated in the
browser, are not persisted in PostgreSQL, and are not presented as running agents.

## Architecture at a glance

```text
Browser
  └─ React 19 Console (Vite, Tailwind 4, shadcn/Radix)
       ├─ /api/v1 proxy
       └─ FastAPI 0.116 (async)
            ├─ PostgreSQL 16  — tenancy foundation + Alembic
            ├─ Redis 7.4      — readiness PING
            └─ OPA 1.22       — readiness /health (no policy center yet)
```

The API exposes a uniform envelope with a request correlation ID, real dependency probes, and
structured handled errors. PostgreSQL RLS policy is defined for membership rows, but Phase 1-A has
no authenticated principal and therefore exposes no tenant-scoped business routes. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and the ADRs for the security reasoning.

## Quick start (Windows PowerShell)

### Prerequisites

- Node.js **22.12+** and pnpm **12.9.1** (`corepack enable`)
- Python **3.12** and [uv](https://docs.astral.sh/uv/) **0.12.3**
- Docker Desktop with Docker Compose v2 (for PostgreSQL, Redis, OPA and E2E)

### 1. Bootstrap once

```powershell
cd E:\openSpec\enterprise-agent-os
pwsh -NoProfile -File scripts/bootstrap.ps1
```

The bootstrap creates an untracked `.env` with random local database, application-role, and Keycloak
secrets, installs the pnpm workspace from the frozen lockfile, and syncs the Python 3.12 environment
from `backend/uv.lock`. Existing `.env` values are preserved and only missing keys are added.

### 2. Run the two development processes

Terminal 1 — infrastructure, explicit migrations, and FastAPI:

```powershell
pwsh -NoProfile -File scripts/dev-api.ps1
```

Terminal 2 — Vite Console:

```powershell
pwsh -NoProfile -File scripts/dev-console.ps1
```

Open **http://127.0.0.1:5173**. API documentation is at **http://127.0.0.1:8000/docs**.

Equivalent raw commands:

```powershell
docker compose up -d --wait postgres redis opa
pwsh -NoProfile -File scripts/migrate.ps1
uv run --directory backend uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
pnpm --filter @eaos/console dev
```

### Optional full container stack

```powershell
pwsh -NoProfile -File scripts/migrate.ps1
docker compose --profile app up -d --build
```

Open **http://127.0.0.1:5173**. Nginx serves the built Console and proxies `/api/` to the API
container. The API container starts Uvicorn only; migrations are an explicit bootstrap-role step.
Stage 1/2 runtime configuration uses the least-privilege app role for API traffic.

The API image accepts `PYPI_INDEX_URL` (default `https://pypi.org/simple`) as a build argument. The
Dockerfile exports pinned hashes from `backend/uv.lock` and installs with `--require-hashes`; a
trusted mirror can be configured in `.env` when the default package CDN is unavailable.

### Optional Keycloak test infrastructure

```powershell
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile keycloak up -d --wait keycloak-db keycloak
pwsh -NoProfile -File scripts/provision-keycloak-test.ps1
```

The test realm is mounted only by `docker-compose.test.yml`; the base topology imports no realm. The
test realm/client are not application authentication and do not authorize any API route.

## API

Base path: `/api/v1`

| Method | Path                 | Purpose                                                       |
| ------ | -------------------- | ------------------------------------------------------------- |
| `GET`  | `/health`            | Process liveness only; never claims dependency health         |
| `GET`  | `/health/ready`      | Real PostgreSQL, Redis, and OPA probes; `503` when degraded   |
| `GET`  | `/agents`            | Read-only seed inventory; optional `status`, `risk`, `search` |
| `GET`  | `/agents/{agent_id}` | One read-only seed record                                     |

Every response is either:

```json
{ "data": {}, "meta": { "request_id": "…", "timestamp": "…" } }
```

or:

```json
{
  "error": { "code": "…", "message": "…", "details": null },
  "meta": { "request_id": "…", "timestamp": "…" }
}
```

## Verification

```powershell
# Frontend lint + TypeScript + Vitest + production build, plus backend Ruff + pytest
pwsh -NoProfile -File scripts/verify.ps1

# Real-stack Playwright E2E and documentation screenshots
pwsh -NoProfile -File scripts/e2e.ps1
```

The latest real results and environment notes live in [docs/VERIFICATION.md](docs/VERIFICATION.md).
No pass record in this repository is invented.

## Security boundaries

- No authentication, OIDC/Keycloak, default administrator, seeded login, or fake user context.
- The Console exposes read-only seed data and health metadata only.
- `.env` is gitignored. Only `.env.example` placeholders are committed.
- CORS is restricted to local Console origins; the API and Console containers are bound to
  `127.0.0.1` in Compose.
- API error responses do not include validation input, database errors, or stack traces.
- PostgreSQL RLS policy is reserved for `tenant_memberships`; effective enforcement requires a
  dedicated non-superuser runtime role and trusted identity claims in Phase 1-B.

## Technology baseline

Frontend: React 19.2.4, TypeScript 5.9.3, Vite 8.0.0, Tailwind CSS 4.2.1, shadcn-style Radix
primitives, React Router 7.13.1, TanStack Query 5.106.0, Zustand 5.0.16, Recharts 3.8.1, React Hook
Form 7.91.0, Zod 4.6.7, Vitest 4.1.2, Playwright 1.64.1.

Backend: Python 3.12, FastAPI 0.116.1, Pydantic 2.11.7, SQLAlchemy 2.0.41, asyncpg 0.30.0, Alembic
1.16.4, redis-py 6.2.0, httpx 0.28.1, pytest 8.4.1, Ruff 0.12.4.

All application dependencies are locked (`pnpm-lock.yaml`, `backend/uv.lock`). The compatibility
choices are recorded in the ADRs.

## Repository map

```text
apps/console/       React Console + Playwright tests
apps/api/           FastAPI container entrypoint
packages/ui/        Shared macOS design system and primitives
packages/api-client Typed, Zod-validated API client
backend/            FastAPI implementation, Alembic, pytest
infrastructure/     Nginx and OPA local configuration
docs/               PRD, architecture, development, ADRs, verification
openspec/           Phase 1-A specification and change record
scripts/            Windows PowerShell bootstrap/dev/E2E helpers
```

## What comes next

Phase 1-B will add authenticated identity and tenant claims, agent registry persistence and
lifecycle, the MCP tool gateway, OPA policy management, and approval workflows. Phase 1-C will add
runs/traces and audit evidence. **This repository intentionally stops at Phase 1-A.**

See [docs/PRD.md](docs/PRD.md) for scope, [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for internals,
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for day-to-day development, and
[docs/VERIFICATION.md](docs/VERIFICATION.md) for actual command results.
