# Architecture

**Status:** Phase 1-A baseline plus Phase 1-B Stage 2 database/Keycloak infrastructure and Stage 3
backend OIDC/JWT authentication
**Last updated:** 2026-11-05

## 1. System context

Enterprise Agent OS is designed for private deployment. Phase 1-A establishes the browser Console,
API boundary, tenancy persistence foundation, and local dependency topology. Identity, execution,
policy management, and operations evidence are intentionally absent.

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ Browser                                                                     │
│  React 19 + Vite + TanStack Query + Zustand + React Hook Form + Recharts    │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │ /api/v1 (Vite proxy or nginx same-origin)
┌───────────────────────────────▼─────────────────────────────────────────────┐
│ FastAPI 0.116 / Python 3.12                                                 │
│  API routes → services → repositories → SQLAlchemy async engine (asyncpg)   │
│  Pydantic Settings + unified envelopes + request context + exception policy │
└───────────────┬──────────────────────┬───────────────────────┬──────────────┘
                │                      │                       │
      ┌─────────▼─────────┐  ┌─────────▼─────────┐  ┌──────────▼──────────┐
      │ PostgreSQL 16     │  │ Redis 7.4         │  │ OPA 1.22            │
      │ tenancy + Alembic │  │ readiness PING    │  │ readiness /health   │
      └───────────────────┘  └───────────────────┘  └─────────────────────┘
```

There is no MinIO, OpenTelemetry collector, agent runtime, MCP gateway, or vector store in Phase 1-A.
Stage 2 adds an optional Keycloak 26.8.1 test infrastructure and a separate Keycloak PostgreSQL
database, plus a non-superuser application DB role. Stage 3 adds strict backend OIDC/JWT validation,
a projected IdentityRepository, protected business routes, and `/api/v1/me`; it does not add Console
login, RLS integration, or Agent persistence to the API.

## 2. Repository boundaries

| Path                  | Responsibility                                                     |
| --------------------- | ------------------------------------------------------------------ |
| `apps/console`        | Browser application, routing, feature composition, Playwright E2E  |
| `packages/ui`         | Shared design tokens integration, primitives, composite UI states  |
| `packages/api-client` | Runtime-validated HTTP client and API types                        |
| `apps/api`            | Container/deployment wrapper only                                  |
| `backend/app`         | FastAPI implementation, schemas, services, repositories, ORM       |
| `backend/migrations`  | Alembic environment and versioned schema changes                   |
| `backend/tests`       | Backend unit and repository tests                                  |
| `infrastructure`      | Nginx and OPA local configuration                                  |
| `openspec`            | Phase specification and change record                              |
| `docs`                | Product, architecture, development, ADR, and verification evidence |

`apps/api` does not duplicate source code. The implementation lives in `backend` so that application
modules, migrations, and tests form one coherent Python project. The wrapper exists because the
requested monorepo structure expresses API deployments under `apps/`.

## 3. Frontend architecture

### Rendering and routing

- Vite SPA, React 19, React Router 7.
- Routes are lazy-loaded; AppShell remains mounted while route chunks load.
- No server-side rendering in Phase 1-A.
- Nginx uses SPA fallback to `index.html`; Vite handles dev fallback.

### State ownership

| State type                    | Owner                             |
| ----------------------------- | --------------------------------- |
| Server state (health, agents) | TanStack Query                    |
| URL state (agent filters)     | React Router `useSearchParams`    |
| Client-only preferences       | Zustand persisted to localStorage |
| Form state and validation     | React Hook Form + Zod             |

Zustand is not used for server data or business records.

### Design system

- Tokens are declared in `apps/console/src/styles.css` using Tailwind CSS 4 `@theme`.
- Shared components live in `packages/ui`; application layout lives in the Console.
- Radix primitives provide dialog, tabs, tooltip, separator, slot, and focus behavior.
- Cards use white surfaces on `--color-canvas`, a hairline border, 14 px radius, and restrained
  layered shadows.
- Tables remain semantic, use captions, and apply horizontal scroll on narrow viewports.
- All implemented surfaces use shared Loading/Empty/Error state components.

### Client error handling

`@eaos/api-client` parses every response with Zod. It normalizes network, HTTP, and contract failures
into `ApiError`. React Query disables retries for 4xx responses and retries transient failures at most
twice. The UI turns errors into accessible `role="alert"` states and displays the server request ID
when present.

Readiness is a special case: the API correctly returns 503 for a degraded dependency set, and the
client converts that error envelope into a typed degraded readiness report so the Console can render
each probe rather than hiding the detail.

## 4. Backend architecture

### Layers

1. **HTTP/API** — validates input, resolves dependencies, translates domain outcomes into HTTP
   envelopes. No database queries here.
2. **Services** — actual probes, seed-inventory reads and tenant-membership rules.
3. **Repositories** — Protocol interfaces and SQLAlchemy implementations; no HTTP concerns.
4. **Domain/persistence models** — SQLAlchemy 2 typed ORM models for the minimal tenancy schema.
5. **Core** — settings, engine construction, responses, error handlers, middleware, logging,
   reserved tenant context.

### Request flow

```text
Request
  → RequestContextMiddleware (validate/generate request ID, time request)
  → CORS
  → route dependency
  → service/repository
  → ApiEnvelope[T] or handled exception
  → response metadata + security headers + correlation header
```

Errors do not leak stack traces, SQL statements, validation input, or raw dependency error strings.

### Configuration

`pydantic-settings` loads the repository-root `.env` and process environment. The database URL is
assembled from discrete fields, URL-encodes credentials, and uses `SecretStr` for the password. There
are no committed passwords or default credentials.

Production initialization does not fail-open: application start requires a configured database
password. Dependency failure affects readiness, not liveness.

### Health semantics

| Endpoint        | Meaning                               | Failure behavior                        |
| --------------- | ------------------------------------- | --------------------------------------- |
| `/health`       | Process is alive and serving          | Only fails if the process/network fails |
| `/health/ready` | PostgreSQL, Redis, OPA are usable now | Returns 503 with safe per-probe details |

Each probe has a bounded timeout. Probe errors are logged with context on the server and replaced
with a generic response detail.

### Tenancy persistence

```text
tenants
  id UUID PK
  slug UNIQUE
  name
  status CHECK(active|suspended)
  created_at, updated_at

users
  id UUID PK
  email UNIQUE
  display_name
  is_active
  created_at, updated_at

tenant_memberships
  id UUID PK
  tenant_id UUID FK → tenants.id (cascade)
  user_id UUID FK → users.id (cascade)
  role CHECK(owner|admin|member|viewer)
  UNIQUE(tenant_id, user_id)
  created_at, updated_at
```

### PostgreSQL RLS reserve

`tenant_memberships` has:

- `ENABLE ROW LEVEL SECURITY`
- `FORCE ROW LEVEL SECURITY`
- policy predicate:
  `tenant_id = NULLIF(current_setting('eaos.tenant_id', true), '')::uuid`

No API route reads this table. Future authenticated requests must set `eaos.tenant_id` transaction-
locally from a verified token claim and use a dedicated non-superuser role. Superusers bypass RLS, and
the local Compose database user is the bootstrap superuser, so Phase 1-A does **not** claim effective
tenant authorization.

### Agent read model

The six records are loaded at API startup from `backend/app/data/agents.json`, validated with Pydantic
at boot, and served through `/api/v1/agents`. This is an explicit Phase 1-A read-only projection. No
agent data is stored in PostgreSQL or fabricated by the client. The API includes a seed notice and
`read_only: true` so downstream surfaces cannot accidentally present the records as live runtime
state.

## 5. Deployment topology

### Local development

- PostgreSQL, Redis, OPA run in Docker.
- FastAPI runs directly under `uv` with reload.
- Vite runs the Console with `/api` proxy.

### Optional container profile

- `api` image runs Alembic, drops to UID 10001, and serves Uvicorn.
- `console` built with pnpm, served by Nginx, proxies `/api/`, applies CSP and security headers.
- All published ports bind to `127.0.0.1`.
- Postgres and Redis use named volumes.
- OPA mounts an intentionally empty policy directory read-only.

No Kubernetes manifests are provided in Phase 1-A.

## 6. Operational and known limitations

- No authenticated principal, tenant administration, or RBAC.
- RLS is reserved but not effectively enforced by the local superuser configuration.
- Seed inventory is replaced by a persistent registry in Phase 1-B.
- No runtime, MCP tool calls, policies, approvals, traces, or audit evidence.
- Readiness includes OPA because it is a declared dependency, but no policy decision is exercised.
- Single API instance, no distributed rate limiting, no key management, no backup automation.
- Docker Hub connectivity may require a reachable registry mirror in restricted networks; image
  versions are pinned in Compose.

## 7. Phase boundaries

Phase 1-B: identity, tenant claims, registry persistence, runtime integration boundary, MCP gateway,
OPA policy management, approvals.  
Phase 1-C: runs, traces, evidence-backed audit.  
No Phase 1-B/C feature is claimed as delivered here.
