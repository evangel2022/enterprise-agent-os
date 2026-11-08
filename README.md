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

| Area                            | Status                | Notes                                                                               |
| ------------------------------- | --------------------- | ----------------------------------------------------------------------------------- |
| Console shell and design system | Implemented           | Responsive macOS-inspired light interface, Radix/shadcn primitives                  |
| Overview                        | Implemented (Console) | Live readiness, seed-inventory statistics; backend Registry API is persistent       |
| Agents                          | Console seed UI       | Search, filters, URL state, empty/error/loading; persistent API integration pending |
| Agent Detail                    | Console seed UI       | API-backed seed record, declared tools, copy ID, tabs; persistent detail pending    |
| Settings                        | Partially implemented | Local UI preferences and live API connection facts                                  |
| Tools & MCP                     | Not implemented       | Explicit placeholder; no fabricated catalog                                         |
| Policies                        | Not implemented       | OPA runs as infrastructure only                                                     |
| Runs & Traces                   | Not implemented       | No runtime or trace store exists                                                    |
| Approvals                       | Not implemented       | No approval engine exists                                                           |
| Audit                           | Not implemented       | No audit evidence chain exists                                                      |
| Authentication                  | Implemented (backend) | OIDC bearer validation, IdentityRepository, protected `/me`; Console login pending  |
| PostgreSQL tenancy schema       | Implemented           | `tenants`, `users`, `tenant_memberships`; membership/tenant RLS implemented         |
| Agent Registry schema           | Implemented (API)     | `agents`, `agent_events`, RLS/grants, Repository/Service, REST API                  |
| Docker local stack              | Implemented           | PostgreSQL 16, Redis 7.4, OPA 1.22.0                                                |

The `/api/v1/agents` routes now read and write the tenant-scoped PostgreSQL registry. The six
Phase 1-A illustrative records are no longer served by the API; Console integration remains future
work.

**Stage 5.5 closure:** the original backend seed-removal task is complete (backend seed files,
catalog service, route fallback, seed response fields, and seed-only tests are gone). **Stage 5.6:**
the API is verified with real Keycloak-signed JWTs and the real `eaos_app` role (174/174 checks).
**Stage 5.7:** the API contract, Keycloak development path, PowerShell examples, and disposable smoke
test are documented and executable. **Stage 6.0:** self-scoped tenant discovery
(`GET /api/v1/me/tenants`) is implemented and verified; API runtime config/process-environment and
migration-owner separation are implemented. **Host Windows identity/ACL isolation remains pending**;
the API process is not yet proven unable to read the host `.env`. The Console still uses its old seed UI
and has no OIDC or tenant context; Console seed cleanup and persistent Registry integration belong to
Stage 6/7.1 and are not claimed complete.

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
- Python **3.13** and [uv](https://docs.astral.sh/uv/) **0.12.3**
- Docker Desktop with Docker Compose v2 (for PostgreSQL, Redis, OPA and E2E)

### 1. Bootstrap once

```powershell
cd E:\openSpec\enterprise-agent-os
pwsh -NoProfile -File scripts/bootstrap.ps1
```

The bootstrap creates an untracked `.env` with random local database, application-role, and Keycloak
secrets, installs the pnpm workspace from the frozen lockfile, and syncs the Python 3.13 environment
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
docker compose --profile migration run --rm migrate
docker compose --profile app up -d --build
```

Open **http://127.0.0.1:5173**. Nginx serves the built Console and proxies `/api/` to the API
container. The API container starts Uvicorn only; migrations are an explicit bootstrap-role step using
the separate `migrate` service. Stage 6.0 separates `AppSettings` from `MigrationSettings`: `AppSettings`
reads process environment only; host launcher scripts pass an explicit allowlist. The API container
receives only `APP_DB_PASSWORD`; it does not contain `.env` or `POSTGRES_PASSWORD`. Host Windows
identity/ACL isolation is still an administrator-gated item.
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

For the complete Keycloak test-realm setup, token flow, local tenant/membership provisioning, examples,
and the Stage 5.7 Smoke Test, see [docs/KEYCLOAK-DEVELOPMENT.md](docs/KEYCLOAK-DEVELOPMENT.md).

## API

Base path: `/api/v1`

| Method  | Path                          | Purpose                                                     |
| ------- | ----------------------------- | ----------------------------------------------------------- |
| `GET`   | `/health`                     | Process liveness only; never claims dependency health       |
| `GET`   | `/health/ready`               | Real PostgreSQL, Redis, and OPA probes; `503` when degraded |
| `GET`   | `/me`                         | Authenticated minimal local principal; no email/OIDC claims |
| `GET`   | `/me/tenants`                 | Active tenant memberships for the current user              |
| `GET`   | `/agents`                     | Tenant-scoped persisted Agent list                          |
| `POST`  | `/agents`                     | Create a draft Agent                                        |
| `GET`   | `/agents/{agent_id}`          | Persisted Agent detail                                      |
| `PATCH` | `/agents/{agent_id}`          | Update metadata/configuration with If-Match                 |
| `POST`  | `/agents/{agent_id}/activate` | Activate with If-Match                                      |
| `POST`  | `/agents/{agent_id}/disable`  | Disable with If-Match                                       |
| `POST`  | `/agents/{agent_id}/archive`  | Archive with reason and If-Match                            |
| `POST`  | `/agents/{agent_id}/restore`  | Restore with reason and If-Match                            |
| `GET`   | `/agents/{agent_id}/events`   | Audit event history; requires `audit:read`                  |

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
- The API defaults to `APP_DB_USER=eaos_app` and refuses startup unless a live catalog check confirms
  a non-superuser, non-BYPASSRLS, non-owner runtime role with the approved grants.
- Membership and tenant RLS, a request-scoped Tenant Context/UoW, and centralized RBAC runtime are
  implemented. The tenant-scoped Agent Registry API is exposed and was verified with real
  Keycloak-signed JWTs and the `eaos_app` role in Stage 5.6.
- The Agent Registry has no physical-delete/purge route. Archiving is the explicit `archive`
  operation; archived slugs remain reserved within their tenant.

## Technology baseline

Frontend: React 19.2.4, TypeScript 5.9.3, Vite 8.0.0, Tailwind CSS 4.2.1, shadcn-style Radix
primitives, React Router 7.13.1, TanStack Query 5.106.0, Zustand 5.0.16, Recharts 3.8.1, React Hook
Form 7.91.0, Zod 4.6.7, Vitest 4.1.2, Playwright 1.64.1.

Backend: Python 3.13, FastAPI 0.116.1, Pydantic 2.11.7, SQLAlchemy 2.0.41, asyncpg 0.30.0, Alembic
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
