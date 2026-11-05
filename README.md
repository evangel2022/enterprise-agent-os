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

| Area                            | Status                  | Notes                                                                              |
| ------------------------------- | ----------------------- | ---------------------------------------------------------------------------------- |
| Console shell and design system | Implemented             | Responsive macOS-inspired light interface, Radix/shadcn primitives                 |
| Overview                        | Implemented             | Live readiness, seed-inventory statistics, Recharts distribution                   |
| Agents                          | Implemented (read-only) | Search, filters, URL state, empty/error/loading states                             |
| Agent Detail                    | Implemented (read-only) | API-backed record, declared tools, copy ID, tabs                                   |
| Settings                        | Partially implemented   | Local UI preferences and live API connection facts                                 |
| Tools & MCP                     | Not implemented         | Explicit placeholder; no fabricated catalog                                        |
| Policies                        | Not implemented         | OPA runs as infrastructure only                                                    |
| Runs & Traces                   | Not implemented         | No runtime or trace store exists                                                   |
| Approvals                       | Not implemented         | No approval engine exists                                                          |
| Audit                           | Not implemented         | No audit evidence chain exists                                                     |
| Authentication                  | Implemented (backend)   | OIDC bearer validation, IdentityRepository, protected `/me`; Console login pending |
| PostgreSQL tenancy schema       | Implemented             | `tenants`, `users`, `tenant_memberships`; RLS policy reserved                      |
| Docker local stack              | Implemented             | PostgreSQL 16, Redis 7.4, OPA 1.22.0                                               |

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
structured handled errors. Phase 1-B Stage 3 adds strict OIDC bearer validation and local
`(issuer, subject)` identity mapping. Non-health API routes are protected; health and readiness remain
public. The Console still uses the Phase 1-A shell and has no browser login yet; Stage 3 backend tests
use a test-only bearer token. See [docs/architecture/IDENTITY-AUTHENTICATION.md](docs/architecture/IDENTITY-AUTHENTICATION.md)
and the ADRs.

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
Stage 1/2 runtime configuration uses the least-privilege app role for API traffic. The API container
also uses the configured OIDC issuer/audience/JWKS settings; browser-visible issuer values stay
`localhost`, while `OIDC_CONTAINER_JWKS_URL` can use Compose DNS (`keycloak:8080`).

The API image accepts `PYPI_INDEX_URL` (default `https://pypi.org/simple`) as a build argument. The
Dockerfile exports pinned hashes from `backend/uv.lock` and installs with `--require-hashes`; a
trusted mirror can be configured in `.env` when the default package CDN is unavailable.

### Optional Keycloak test infrastructure

```powershell
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile keycloak up -d --wait keycloak-db keycloak
pwsh -NoProfile -File scripts/provision-keycloak-test.ps1
```

The test realm is mounted only by `docker-compose.test.yml`; the base topology imports no realm. The
test realm/client are test-only; the direct-grant client is never a Console or production login path.
Stage 3 backend integration can be checked with:

```powershell
pwsh -NoProfile -File scripts/verify-oidc-api.ps1 -EnvFile .env
```

## API

Base path: `/api/v1`

| Method | Path                 | Purpose                                                     |
| ------ | -------------------- | ----------------------------------------------------------- |
| `GET`  | `/health`            | Process liveness only; never claims dependency health       |
| `GET`  | `/health/ready`      | Real PostgreSQL, Redis, and OPA probes; `503` when degraded |
| `GET`  | `/me`                | Authenticated minimal local principal; no email/OIDC claims |
| `GET`  | `/agents`            | Protected read-only seed inventory                          |
| `GET`  | `/agents/{agent_id}` | Protected read-only seed record                             |

All routes except `/health` and `/health/ready` require a valid OIDC bearer token. Missing/invalid
tokens return `401` with an OAuth2 bearer challenge; a valid token without an active local user
returns `403`.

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

# Stage 3 real Keycloak/API authentication check (requires Keycloak + API running)
pwsh -NoProfile -File scripts/verify-oidc-api.ps1 -EnvFile .env

# Authenticated browser behavior tests; set PLAYWRIGHT_AUTH_TOKEN in the test process.
# The Console browser login flow is not implemented in Stage 3.
pwsh -NoProfile -File scripts/e2e.ps1
```

The latest real results and environment notes live in [docs/VERIFICATION.md](docs/VERIFICATION.md).
No pass record in this repository is invented.

## Security boundaries

- Backend OIDC authentication is implemented; no default administrator, seeded login, JIT provisioning,
  email-based linking, or development auth bypass exists.
- The Console still exposes read-only seed data and has no browser login yet; it must not be described
  as authenticated until the frontend OIDC flow lands.
- `.env` is gitignored. Only `.env.example` placeholders are committed.
- CORS is restricted to local Console origins; the API and Console containers are bound to
  `127.0.0.1` in Compose.
- API error responses do not include validation input, database errors, token material, or stack traces.
- `eaos_app` remains least-privileged; users access is limited to the four approved identity columns.
- PostgreSQL RLS remains deferred to the tenant/RLS stage; the application role is not a superuser.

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
