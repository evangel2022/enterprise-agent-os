# Architecture

**Status:** Phase 1-A baseline plus Phase 1-B Stage 2 database/Keycloak infrastructure, Stage 3
backend OIDC/JWT authentication, Stage 4 database/tenant-context/RBAC foundation, Stage 5.1
Agent Registry schema, Stage 5.2 Agent RLS/least-privilege grants, Stage 5.3 Agent
Repository/Service, Stage 5.4 Agent Registry REST API, Stage 5.5 backend seed removal closure,
Stage 5.6 real Keycloak/PostgreSQL API verification, Stage 5.7 API/developer documentation, and
Stage 6.0 tenant discovery/credential-isolation gate closure
**Last updated:** 2026-11-06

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
│ FastAPI 0.116 / Python 3.13                                                 │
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
a projected IdentityRepository, protected business routes, and `/api/v1/me`. Stage 4 adds membership
lifecycle/RBAC schema, user-scoped Membership and membership-bound Tenant RLS/grants, a Membership
Resolver, Tenant Context, a request-scoped Unit of Work, and a centralized RBAC runtime. Stage 5.1 adds
persistent Agent and generic Agent-event tables with constraints and immutable-field protection. It
does not add Agent RLS/grants, API/repository/service code, or Console Registry UI.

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
5. **Core** — settings, engine construction, responses, error handlers, middleware, logging, JWT
   validation, request UoW, tenant context.

### Request flow

```text
Request
  → RequestContextMiddleware (validate/generate request ID, time request)
  → CORS
  → get_request_uow (one explicit transaction)
  → require_authenticated_principal (JWT; local user; set eaos.user_id)
  → tenant routes: get_tenant_context (X-Tenant-ID; MembershipResolver; set eaos.tenant_id)
  → service/repository (same session/transaction)
  → commit on success / rollback on exception
  → ApiEnvelope[T] or handled exception
  → response metadata + security headers + correlation header
```

Errors do not leak stack traces, SQL statements, validation input, or raw dependency error strings.

### Configuration

`pydantic-settings` reads the API process environment. There are two separate models:

- `AppSettings` reads **process environment only** (`env_file=None`) and contains only API runtime
  settings: database location, `APP_DB_USER`/`APP_DB_PASSWORD`, OIDC, Redis, OPA, CORS, and readiness.
  It has no owner username/password and no migration URL.
- `MigrationSettings` reads the migration-only `.env` and contains `POSTGRES_USER`/`POSTGRES_PASSWORD`
  plus the migration URL. It is imported only by Alembic.

`app.state.settings` is `AppSettings`; the API image does not copy `.env`; the API container receives
only the app runtime secret. A separate Compose `migrate` service receives the owner credential.
Host-run launchers use an explicit API environment allowlist: migrate first, clear owner variables,
then start Uvicorn with no `POSTGRES_USER`/`POSTGRES_PASSWORD`. This is process-environment isolation;
the host Windows identity still needs a separate ACL/isolation gate. Dependency failure affects
readiness, not liveness.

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
  tenant_id UUID FK → tenants.id (restrict)
  user_id UUID FK → users.id (restrict)
  role CHECK(owner|admin|operator|auditor|viewer)
  status CHECK(active|suspended|revoked)
  revoked_at, revoked_by
  partial UNIQUE(tenant_id, user_id) WHERE status <> 'revoked'
  created_at, updated_at
```

### PostgreSQL RLS — Stage 4 foundation

`tenant_memberships` has ENABLE/FORCE RLS and a user-scoped SELECT policy:
`user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid`. The old tenant-only FOR ALL
policy was replaced; writes are denied by restrictive policies and missing grants.

`tenants` has ENABLE/FORCE RLS and a membership-bound SELECT policy requiring `status='active'` and
an active membership for the current `eaos.user_id`; writes are denied. Tenant discovery intentionally
does not require `eaos.tenant_id`.

Stage 4.3/4.4 adds `get_request_uow`, which owns one explicit transaction per request. Authentication
sets `eaos.user_id` with parameterized transaction-local `set_config(..., true)`; the Membership
Resolver reads the selected active membership and active tenant under RLS before
`get_tenant_context` sets `eaos.tenant_id`. Duplicate `X-Tenant-ID` headers are rejected with 400
instead of choosing one arbitrarily. A UoW rejects tenant switching; commit/rollback clears both GUCs
before the connection returns to the pool. The tenant-scoped Agent Registry API is exposed through the
same Request UoW and TenantContext chain.
`GET /api/v1/me/tenants` is a separate authenticated discovery read: it sets only `eaos.user_id` and
does not set `eaos.tenant_id`; it returns active memberships in active tenants under the existing
membership/tenant RLS and `eaos_app` column grants. It is selector data, not tenant authorization.
`eaos_app` remains non-owner, non-superuser, NOBYPASSRLS, with column-only grants. At startup the API
queries the live catalog and refuses to start unless the actual runtime role is `eaos_app`, is not
SUPERUSER/BYPASSRLS, owns no tables/database, has no role memberships or `SET ROLE eaos` ability, has
only approved column grants, and cannot create schema objects. Runtime credentials use
`APP_DB_USER`/`APP_DB_PASSWORD`; `POSTGRES_USER`/`POSTGRES_PASSWORD` remain migration-only.

Stage 4 decisions are recorded in [ADR-0010](ADR/0010-membership-resolver.md),
[ADR-0011](ADR/0011-rbac.md), [ADR-0012](ADR/0012-membership-lifecycle.md), and
[ADR-0013](ADR/0013-tenant-selection.md); ADR-0008 records the tenant/database role boundary.

Task 4.6 uses a disposable test-only tenant-owned table with explicit RLS and explicit test grants to
prove object-level isolation, including repository queries that deliberately omit a tenant filter. That
table is not a production schema object and is not added by Alembic; the test-only FastAPI app is not
mounted on the production application.

### RBAC runtime — Stage 4.5

`app/core/rbac.py` owns the single immutable permission registry. Permission strings are matched
exactly; there is no JWT role source, client permission, dynamic mapping, or request-level mutation.
`AuthorizationService` consumes the verified `TenantContext` only, never the JWT or request parameters.
`require_permission(...)` resolves the TenantContext first and then enforces the permission dependency;
unknown/empty permissions and unknown roles default to 403 `permission_denied`.

| Permission               | Owner | Admin | Operator | Auditor | Viewer |
| ------------------------ | ----- | ----- | -------- | ------- | ------ |
| `agent:read`             | yes   | yes   | yes      | yes     | yes    |
| `agent:create`           | yes   | yes   | yes      | no      | no     |
| `agent:update`           | yes   | yes   | yes      | no      | no     |
| `agent:activate`         | yes   | yes   | no       | no      | no     |
| `agent:disable`          | yes   | yes   | no       | no      | no     |
| `agent:archive`          | yes   | yes   | no       | no      | no     |
| `agent:restore`          | yes   | yes   | no       | no      | no     |
| `audit:read`             | yes   | yes   | no       | yes     | no     |
| `member:read`            | yes   | yes   | no       | yes     | no     |
| `member:manage`          | yes   | yes   | no       | no      | no     |
| `tenant:settings:manage` | yes   | no    | no       | no      | no     |

RBAC is defense-in-depth alongside RLS; it does not replace row-level tenant isolation. `/api/v1/agents`
is now a tenant-scoped persisted registry API. The API requires a server-validated TenantContext and
enforces the permissions above; PostgreSQL RLS remains the final row boundary.

### Agent Registry REST API — Stage 5.4

The static six-record seed API has been removed. `/api/v1/agents` now exposes the tenant-scoped
PostgreSQL registry through the Stage 5.3 `AgentService` and the request UoW:

- list/detail, create, metadata/config update;
- activate, disable, archive, restore;
- bounded Agent-event history requiring `audit:read`;
- keyset pagination with opaque cursors and stable `(created_at, id)` ordering;
- strong ETag `"agent-r{revision}"` and mandatory `If-Match` for all mutations;
- domain-to-HTTP error mapping with the existing error envelope and request ID.

All routes resolve the verified TenantContext and RBAC before service work. No route contains Agent
business SQL, creates a second transaction, uses an admin connection, or trusts a client tenant ID.

The request ID is now always server-generated by the middleware. The client `X-Request-ID` is retained
only as a diagnostic correlation value and cannot become the audit request ID. Stage 5.4 passes the
server request ID into Agent events.

### Agent Registry schema — Stage 5.1

Migration `0006_agent_registry` creates:

- `agents`: UUID, tenant ownership, permanent tenant-unique slug, lifecycle status, type/risk, JSONB
  configuration, revision, creator/updater, archive metadata, timestamps;
- `agent_events`: generic Agent event journal with actor/action/status/reason/revision/request ID and
  sanitized metadata;
- tenant/slug and tenant/id uniqueness, composite event FK, checks, indexes, and a trigger preventing
  updates to `id`, `tenant_id`, `slug`, `created_by`, and `created_at`.

The tables are owned by `eaos`; Stage 5.2 adds `eaos_app` column grants and Agent RLS. Stage 5.3 adds
the Repository/Service layer; Stage 5.4 replaces the seed API with the persisted registry API above.
Stage 5.5 closes the original backend seed-removal task: the backend seed files, service, route,
response fields, and seed tests are gone. Stage 5.6 verifies the complete API path with real
Keycloak-signed JWTs and the real `eaos_app` role, including JWKS rotation, expiry, tenant isolation,
five-role RBAC, ETag/lifecycle/journal and atomic rollback. The Console still uses its old seed UI and
is not connected to the persisted API; its OIDC/tenant integration and seed UI cleanup remain Stage
6/7.1.

### Agent RLS — Stage 5.2

Migration `0007_agent_rls_grants` enables and forces RLS on `agents` and `agent_events`. Policies require
all of:

- `eaos.tenant_id` matching the row/event tenant;
- `eaos.user_id` matching an active `tenant_memberships` row for that tenant;
- the tenant status is `active`;
- for events, the composite `(tenant_id, agent_id)` relationship to `agents`;
- Agent INSERT requires `created_by` and `updated_by` to equal the current user; Agent UPDATE requires
  `updated_by` to equal the current user; event INSERT requires `actor_user_id` to equal the current
  user.

`eaos_app` receives column-only Agent SELECT/INSERT/UPDATE grants; no Agent DELETE and no event
UPDATE/DELETE grants. Restrictive deny policies backstop accidental future grants. The startup runtime
guard verifies both tables' ENABLE/FORCE RLS, exact policy set, policy predicates, approved column
privileges, absent table-level/forbidden privileges, PUBLIC absence, and the composite event FK.

Stage 5.2 added no Agent repository/service/API. Stage 5.3 adds the tenant-scoped Repository/Service
described below. Stage 5.4 replaces the former static seed route with the persisted Agent Registry API;
the Console client is not yet integrated.

### Agent Repository and Service — Stage 5.3

`backend/app/repositories/agent_repository.py` and `agent_event_repository.py` are tenant-scoped
repositories. They receive the request UoW session and the verified tenant UUID; they never commit,
open a second transaction, delete Agents, or expose events for mutation. Agent creation uses only the
approved PostgreSQL INSERT columns, allowing the database to own UUID/timestamp defaults.

`backend/app/services/agent_service.py` owns:

- RBAC checks through the immutable `AuthorizationService` registry;
- configuration validation (`schema_version=1`, tags, declared_tools, 64 KiB limit);
- lifecycle transitions and reason rules;
- atomic revision compare-and-update;
- one audit event per successful mutation, using the authenticated actor and server-supplied request ID.

The service intentionally has no FastAPI/HTTP dependency. Domain exceptions are translated by Stage 5.4.
The caller supplies the request ID; Stage 5.4 passes `request.state.request_id` into `AgentService`.
There is no API implementation gap: Stage 5.7 documents the current contract and executable examples.

`AgentService` does not commit. Agent and event writes are committed or rolled back only by the request
UoW.

## 5. Deployment topology

### Local development

- PostgreSQL, Redis, OPA run in Docker.
- FastAPI runs directly under `uv` with reload.
- Vite runs the Console with `/api` proxy.

### Optional container profile

- `api` image serves Uvicorn only; it does not run Alembic and does not contain `.env`.
- `migrate` is a separate one-shot Compose service with the owner credential and `alembic upgrade head`.
- `console` built with pnpm, served by Nginx, proxies `/api/`, applies CSP and security headers.
- All published ports bind to `127.0.0.1`.
- Postgres and Redis use named volumes.
- OPA mounts an intentionally empty policy directory read-only.

No Kubernetes manifests are provided in Phase 1-A.

## 6. Operational and known limitations

- Authentication, tenant context/UoW, tenant discovery, RBAC runtime, and the persisted Agent Registry
  API exist; tenant administration and Console login remain pending.
- The API runtime has no migration owner credential; migration is a separate explicit process/service.
- Membership/tenant/Agent RLS, request-local GUC cleanup, and RBAC enforcement are implemented.
- The static seed inventory has been removed from the backend; Console integration remains future work.
- No runtime, MCP tool calls, policies, approvals, traces, or audit evidence.
- Readiness includes OPA because it is a declared dependency, but no policy decision is exercised.
- Single API instance, no distributed rate limiting, no key management, no backup automation.
- Docker Hub connectivity may require a reachable registry mirror in restricted networks; image
  versions are pinned in Compose.

## 7. Phase boundaries

### PostgreSQL test harness

The F1 test harness uses an isolated `--internal` PostgreSQL cluster per run, no host-published
database port, and separate runtime/migration identities. Runtime code must use `eaos_app`
(`NOSUPERUSER`, `NOBYPASSRLS`, `NOINHERIT`, column grants only); Alembic uses
`eaos_test_migration_<runid>` with its own secret and object ownership. A marker created before
Alembic is verified before any migration. SQLAlchemy `URL.create()` and secret files replace raw DSNs.
This is test infrastructure only; it is not a production runtime or proof that RLS tests have passed.

Phase 1-B: identity, tenant claims, registry persistence, runtime integration boundary, MCP gateway,
OPA policy management, approvals.  
Phase 1-C: runs, traces, evidence-backed audit.  
No Phase 1-B/C feature is claimed as delivered here.
