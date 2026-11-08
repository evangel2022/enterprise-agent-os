# Development guide

## Prerequisites

| Tool    | Version used                   | Notes                                  |
| ------- | ------------------------------ | -------------------------------------- |
| Node.js | 22.12+ (verified on 26.13.0)   | `package.json` engine range            |
| pnpm    | 12.9.1                         | Declared via `packageManager`          |
| Python  | 3.13.x                         | `backend/.python-version`              |
| uv      | 0.12.3                         | Creates the locked backend environment |
| Docker  | Docker Desktop with Compose v2 | PostgreSQL, Redis, OPA, E2E            |

Windows PowerShell 7 is the primary documented developer path. CI runs the same gates on Ubuntu.

## First-time setup

```powershell
cd E:\openSpec\enterprise-agent-os
pwsh -NoProfile -File scripts/bootstrap.ps1
```

The script:

1. creates `.env` from `.env.example` if missing, replacing the placeholder with a generated random
   local Postgres password (the secret is not printed);
2. runs `pnpm install --frozen-lockfile`;
3. runs `uv sync --directory backend --frozen`.

`.env` is ignored by Git. Do not replace it with a committed secret.

## Daily workflow

Start Docker Desktop first. Then run these in two terminals.

### API + dependencies

```powershell
pwsh -NoProfile -File scripts/dev-api.ps1
```

This starts PostgreSQL, Redis, and OPA, waits for health, runs the explicit migration script as the
bootstrap role, and runs Uvicorn with reload on port 8000. The API never auto-migrates.

### Keycloak test infrastructure (optional)

```powershell
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile keycloak up -d --wait keycloak-db keycloak
pwsh -NoProfile -File scripts/provision-keycloak-test.ps1
```

The base Compose topology imports no realm. The test realm (`enterprise-agent-os-test`) is mounted only
by `docker-compose.test.yml`; its Direct Access Grant client is test-only and the test SPA client keeps
Direct Access Grant disabled. Keycloak is at http://localhost:8180. Stage 3 and Stage 5.6 use this real
test realm for JWT/JWKS, `/api/v1/me`, `/api/v1/me/tenants`, and Agent API integration tests. Direct
Grant is never a browser or production login path. Full instructions, including local
tenant/membership provisioning and the browser/Direct Grant boundary, are in
[KEYCLOAK-DEVELOPMENT.md](KEYCLOAK-DEVELOPMENT.md).

```powershell
# Requires the test Keycloak and API stack to be running.
pwsh -NoProfile -File scripts/verify-oidc-api.ps1 -EnvFile .env
```

### Agent Registry developer path (Stage 5.7)

The complete local path is:

```text
environment → PostgreSQL/Redis/OPA + test Keycloak → migrations
→ API → Keycloak token → local tenant/membership → Agent API
→ PowerShell examples → Smoke Test → events → troubleshooting
```

1. Bootstrap once and start PostgreSQL/Redis/OPA.
2. Start the test Keycloak overlay and provision the real test user.
3. Apply migrations, then provision the local test tenant/membership:

```powershell
pwsh -NoProfile -File scripts/migrate.ps1
pwsh -NoProfile -File scripts/provision-keycloak-test.ps1
pwsh -NoProfile -File scripts/provision-stage5-7-dev-tenant.ps1 -TenantSlug "dev-agent-tenant" -Role owner
```

4. Start the API (`scripts/dev-api.ps1`) and obtain a test token using
   [KEYCLOAK-DEVELOPMENT.md](KEYCLOAK-DEVELOPMENT.md).
5. Call `/api/v1/me`, then `/api/v1/me/tenants` to discover active memberships, then `/api/v1/agents`
   with `X-Tenant-ID`.
6. Run the documented examples:

```powershell
$env:EAOS_API_BASE = "http://127.0.0.1:8000"
$env:EAOS_ACCESS_TOKEN = $accessToken
$env:EAOS_TENANT_ID = $tenantId
pwsh -NoProfile -File scripts/examples/agent-registry-api.ps1
```

7. Run the disposable real-Keycloak smoke test:

```powershell
pwsh -NoProfile -File scripts/verify-stage5-7.ps1
# Stage 6.0 tenant discovery + credential isolation:
pwsh -NoProfile -File scripts/verify-stage6-0.ps1
```

It creates a disposable database, starts the API as `eaos_app`, runs the smoke checks and PowerShell
examples, and drops the database. It does not modify existing tenant data.

The Stage 5.6 real Keycloak/PostgreSQL verifier remains available:

```powershell
pwsh -NoProfile -File scripts/verify-stage5-6.ps1
```

Local development, automated test, and production are different environments:

- **Local development** uses `.env`, the test Keycloak realm, and a local PostgreSQL database.
- **Automated tests** use disposable databases and test-only Keycloak users/clients; no production data.
- **Production** requires a real realm, Authorization Code + PKCE, verified tenant membership, and a
  deployment review. Browser login is Stage 6 and is not implemented.

### Database role and column grants

```powershell
pwsh -NoProfile -File scripts/bootstrap-stage2.ps1
pwsh -NoProfile -File scripts/verify-db-security.ps1
```

`eaos` remains the migration/bootstrap role. `eaos_app` is a non-superuser, non-BYPASSRLS runtime role
with only column-level reads on the approved `users` identity columns; the API runtime uses it. The
manual bootstrap and real-DB verification commands above are the source of truth for role/grant changes.

Runtime credentials are separate: `APP_DB_USER`/`APP_DB_PASSWORD` are consumed by the API engine;
`POSTGRES_USER`/`POSTGRES_PASSWORD` are migration/bootstrap-only. `AppSettings` reads process
environment only and has no owner fields; `MigrationSettings` is Alembic-only. `docker-compose.yml` and
the host launcher helper set only the app allowlist. The Stage 5.6/5.7 scripts migrate first, remove
`POSTGRES_PASSWORD`/`POSTGRES_USER`, and start Uvicorn through
`scripts/lib/run-api-allowlisted.ps1`; the launcher clears inherited environment and sets only the API
allowlist. This does not by itself isolate the host Windows filesystem identity; a dedicated API
identity/ACL remains an administrator-gated item. The project target is Python 3.13; the future
migration runtime uses CPython 3.13.17 under the time-bounded security exception in
[ADR-0015](ADR/0015-python-313-security-exception.md). That runtime is not installed or validated by
this document. Before accepting requests, the API queries the live
PostgreSQL catalog and fails startup unless the actual role is `eaos_app`, not
SUPERUSER/BYPASSRLS, owns no tables/database, has no role memberships or `SET ROLE eaos` capability,
has only the approved column grants, and cannot create schema objects. Unit SQLite tests stub this live
check; `scripts/verify-stage4-runtime-role.ps1` exercises it against real PostgreSQL roles.

Stage 4.3/4.4 uses one `RequestUnitOfWork` transaction per request. Authentication sets
`eaos.user_id` transaction-locally; `get_tenant_context` parses `X-Tenant-ID` and verifies an active
Membership and active Tenant before setting `eaos.tenant_id`. Missing/malformed tenant selectors are
400; absent/suspended/revoked membership or suspended tenant is 403. The tenant-scoped Agent Registry
API is exposed through this chain; the dependency is also tested with a test-only route and the
disposable PostgreSQL suite. `GET /api/v1/me/tenants` is a separate authenticated discovery read that
sets only `eaos.user_id`, does not require `X-Tenant-ID`, and returns only active memberships in active
tenants.

Stage 4.5 adds centralized RBAC in `backend/app/core/rbac.py`: ten permissions, five roles, an immutable
role matrix, and `require_permission(...)` after TenantContext construction. Unknown/empty permissions,
unknown roles, missing context, and absent/inactive membership fail closed with 403. The role is always
taken from the verified Membership, never from JWT or request fields. No membership-write API exists yet.

Stage 4.6 adds a disposable cross-tenant security suite:

```powershell
pwsh -NoProfile -File scripts/verify-stage4-cross-tenant.ps1
```

It creates a test-only tenant-owned table with RLS inside the disposable database, uses the real
`eaos_app`, UoW, JWT authentication dependency, MembershipResolver, TenantContext, and RBAC dependency,
and then drops the database. The table and test-only routes are not part of production or Alembic.

### Console

```powershell
pwsh -NoProfile -File scripts/dev-console.ps1
```

Open http://127.0.0.1:5173.

### Containerized alternative

```powershell
# Explicit migration service with the owner credential:
docker compose --profile migration run --rm migrate

# API container receives only APP_DB_USER/APP_DB_PASSWORD:
docker compose --profile app up -d --build
docker compose --profile app logs -f api console
```

The API container starts Uvicorn only; it does not run migrations, does not contain `.env`, and never
receives `POSTGRES_PASSWORD`. The Console container serves the production bundle via Nginx and proxies
`/api` to the API. Keycloak is opt-in via
the `keycloak` profile and the test overlay; it is not required for the base Phase 1-A stack. The API
now protects non-health routes with OIDC bearer authentication; the Console browser login flow is not
part of Stage 3 and must not be treated as implemented. Playwright behavior tests require a test-only
`PLAYWRIGHT_AUTH_TOKEN` in the test process; it must never be persisted or committed.

## Environment variables

| Variable                                                              | Default                    | Purpose                                           |
| --------------------------------------------------------------------- | -------------------------- | ------------------------------------------------- |
| `ENVIRONMENT`                                                         | `development`              | `development`, `test`, `staging`, or `production` |
| `LOG_LEVEL`                                                           | `INFO`                     | Python log verbosity                              |
| `POSTGRES_HOST`                                                       | `127.0.0.1`                | Database host                                     |
| `POSTGRES_PORT`                                                       | `5432`                     | Database port                                     |
| `POSTGRES_DB`                                                         | `enterprise_agent_os`      | Database name                                     |
| `POSTGRES_USER`                                                       | `eaos`                     | Migration/bootstrap database user                 |
| `POSTGRES_PASSWORD`                                                   | required                   | Local generated bootstrap secret in `.env`        |
| `APP_DB_USER`                                                         | `eaos_app`                 | Least-privilege application runtime role          |
| `APP_DB_PASSWORD`                                                     | required                   | Locally generated Stage 2 secret in `.env`        |
| `KEYCLOAK_HTTP_PORT`                                                  | `8180`                     | Keycloak loopback host port                       |
| `KEYCLOAK_DB_NAME`, `KEYCLOAK_DB_USER`                                | `keycloak`                 | Dedicated Keycloak database identity              |
| `KEYCLOAK_DB_PASSWORD`                                                | required                   | Local generated Keycloak DB secret in `.env`      |
| `KEYCLOAK_ADMIN_USER`, `KEYCLOAK_ADMIN_PASSWORD`                      | `admin`, required          | Local Keycloak bootstrap admin                    |
| `KEYCLOAK_TEST_REALM`, `KEYCLOAK_TEST_DIRECT_CLIENT`                  | test values                | Test-only realm/client identity                   |
| `KEYCLOAK_TEST_USER`, `KEYCLOAK_TEST_USER_PASSWORD`                   | test values, required      | Isolated test user credential                     |
| `OIDC_ISSUER_URL`, `OIDC_AUDIENCE`                                    | test issuer/API audience   | Exact issuer and required API audience            |
| `OIDC_JWKS_URL`                                                       | issuer JWKS endpoint       | Host-run API trusted JWKS endpoint                |
| `OIDC_CONTAINER_JWKS_URL`                                             | Compose `keycloak:8080`    | JWKS endpoint for containerized API               |
| `OIDC_ALLOWED_ALGORITHMS`                                             | `RS256`                    | Explicit asymmetric allowlist                     |
| `OIDC_JWKS_CACHE_TTL_SECONDS`, `OIDC_JWKS_REFRESH_COOLDOWN_SECONDS`   | `300`, `5`                 | JWKS cache/unknown-kid refresh controls           |
| `OIDC_CLOCK_SKEW_SECONDS`, `OIDC_HTTP_TIMEOUT_SECONDS`                | `30`, `5.0`                | Claim skew and JWKS network timeout               |
| `REDIS_URL`                                                           | `redis://127.0.0.1:6379/0` | Readiness target                                  |
| `OPA_URL`                                                             | `http://127.0.0.1:8181`    | OPA base URL                                      |
| `READINESS_TIMEOUT_SECONDS`                                           | `2.0`                      | Per-probe timeout, max 30                         |
| `API_CORS_ORIGINS`                                                    | local Vite origins         | Comma-separated allowed origins                   |
| `VITE_API_BASE_URL`                                                   | `/api/v1`                  | Browser API base path                             |
| `VITE_API_PROXY_TARGET`                                               | `http://127.0.0.1:8000`    | Vite dev proxy target                             |
| `API_PORT`, `CONSOLE_PORT`, `POSTGRES_PORT`, `REDIS_PORT`, `OPA_PORT` | standard local ports       | Compose host ports                                |

The database URL is assembled in code; do not place a full URL with a password into source files.

## Migrations

```powershell
pwsh -NoProfile -File scripts/migrate.ps1
uv run --directory backend alembic current
uv run --directory backend alembic downgrade -1  # local development only
```

The Phase 1-B identity revisions are `0002_oidc_identity_columns`, `0003_oidc_pair_constraint`,
`0004_membership_lifecycle_rbac`, and `0005_tenant_rls_grants`. Stage 4 adds membership lifecycle
status, five-role RBAC, history-preserving FKs, user-scoped Membership RLS, membership-bound Tenant RLS,
and minimum column grants. Stage 5.1 adds `0006_agent_registry` with the Agent/event schema, constraints,
indexes, and immutable-field trigger. Stage 5.2 adds `0007_agent_rls_grants` with Agent/event RLS and
least-privilege column grants; it adds no Agent API/Repository/Service. Stage 5.3 adds the tenant-scoped
Agent repositories, configuration/lifecycle validation, optimistic concurrency, and agent service with
same-transaction audit events; it adds **no migration**. Stage 5.4 replaces the static seed API with the
persistent Agent Registry REST API, ETag/If-Match, keyset pagination, event history, and server-owned
request IDs; it adds **no migration**. Stage 5.5 closes the original backend seed-removal task and adds
**no migration**. Stage 5.7 adds documentation, Keycloak/developer guides, executable examples, and a
disposable smoke test; it adds **no migration and no business code**. Stage 6.0 adds tenant discovery
and runtime credential separation; it adds **no migration**. Migration execution uses the `eaos`
bootstrap role. The API entrypoint never runs Alembic.

Stage 5.4 wires the middleware's server-generated `request.state.request_id` into `AgentService`. Client
`X-Request-ID` values are retained only as diagnostic correlation and are never used as audit IDs.
Stage 5.5 closes the original backend seed-removal task: the backend seed catalog, service, route,
response fields, and seed tests are removed. Stage 5.6 verifies this API with real Keycloak-signed
tokens and the real `eaos_app` role; the automated test uses the test realm's Direct Grant client, while
browser Authorization Code + PKCE remains Stage 6. The Console still requires Stage 6 identity/tenant
work and Stage 7.1 seed-UI cleanup/persistent Registry integration.

To reset only local containers and data:

```powershell
docker compose down -v
docker compose up -d --wait postgres redis opa
uv run --directory backend alembic upgrade head
```

`down -v` destroys local PostgreSQL and Redis volumes. Never run it against a shared environment.

## Backend development

```powershell
uv sync --directory backend
uv run --directory backend ruff check .
uv run --directory backend ruff format .
uv run --directory backend pytest
uv run --directory backend pytest tests/test_agent_service.py -q
```

Tests set deterministic test-only environment values in `backend/tests/conftest.py`. Repository tests
use in-memory SQLite; production uses PostgreSQL through asyncpg. PostgreSQL migration and RLS are
verified against the real Docker service, not inferred from SQLite.

The F1 PostgreSQL harness is ready for a separately authorized disposable run. It expects explicit
`EAOS_TEST_*` markers, `postgres:5432`, `eaos_app`, a per-run migration role and secret files. It
does not read root `.env` or protected migration/API files; missing or malformed test configuration
fails closed. The fixtures do not start PostgreSQL. See
[ADR-0016](ADR/0016-postgresql-test-harness.md).

New endpoints belong in `app/api/routes`, with business logic in `app/services` and persistence in
`app/repositories`. Route handlers should only validate/translate HTTP and call services. Raise
`AppError` for expected, safe HTTP failures.

## Frontend development

```powershell
pnpm --filter @eaos/console dev
pnpm --filter @eaos/console typecheck
pnpm --filter @eaos/console test
pnpm --filter @eaos/console build
```

The design system is in `packages/ui`. When adding shared visual behavior, use the existing tokens and
primitives rather than page-local duplicates. Keep server data in TanStack Query, not Zustand.

To add a Console page:

1. create a page component under `apps/console/src/pages`;
2. lazy-load it in `apps/console/src/App.tsx`;
3. add navigation metadata in `components/layout/navigation.ts`;
4. add a document title, accessibile heading, and explicit loading/error/empty behavior;
5. cover the interaction with Vitest or Playwright;
6. update the scope table and implementation status.

## Tests and verification

```powershell
# All non-E2E gates (frontend + backend)
pwsh -NoProfile -File scripts/verify.ps1

# E2E: dependencies + migrations + Chromium + full stack
pwsh -NoProfile -File scripts/e2e.ps1

# Documentation screenshots only (also embedded in the E2E suite)
pnpm --filter @eaos/console exec playwright test e2e/screenshots.spec.ts
```

Playwright starts Vite and Uvicorn automatically. Uvicorn expects the Docker dependencies to be
running and migrated; `scripts/e2e.ps1` handles both. Screenshots are written to `docs/screenshots`.

Test layers:

- **pytest** — config, envelope, error mapping, readiness shape, persistent Agent API helpers,
  repository behavior, tenancy rules, Agent service/lifecycle/configuration.
- **Vitest** — pure filtering and URL state, typed client parsing/error handling, shared UI states,
  Agents and Agent Detail interactions.
- **Playwright** — Overview live data, agent filtering/detail, unimplemented module honesty, mobile
  drawer and preference interaction, skip link, screenshot capture.

## CI

`.github/workflows/ci.yml` has three jobs:

1. Console lint, type-check, Vitest, build.
2. API Ruff and pytest on Python 3.13 with uv.
3. Playwright against real Docker Compose PostgreSQL/Redis/OPA, including migrations and a Chromium
   install.

The E2E job creates an ephemeral `.env` with an OpenSSL-generated password, so no credential is
committed.

## Troubleshooting

### `docker compose` cannot pull images

Some restricted networks cannot reach Docker Hub. Use an organization-approved registry mirror or
public ECR mirror and retag the exact pinned image locally. Do not replace tags with `latest`. The
Compose configuration deliberately remains on official image names for portability.

### Readiness is degraded

```powershell
docker compose ps
docker compose logs postgres redis opa
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ready
```

The API returns 503 with named dependency checks. Individual service logs are the source of detailed
failure reasons; the public API intentionally does not echo infrastructure errors.

### Port already in use

Change the relevant host port in `.env` (`POSTGRES_PORT`, `REDIS_PORT`, `OPA_PORT`, `API_PORT`,
`CONSOLE_PORT`). Update `REDIS_URL`/`OPA_URL`/proxy targets consistently.

### TypeScript cannot resolve a workspace package

```powershell
pnpm install --frozen-lockfile
pnpm typecheck
```

The workspace packages export TypeScript source directly; there is no separate UI build step.

### Playwright's browser download is slow or blocked

The test suite works with Playwright's bundled Chromium. If the Playwright CDN is unavailable but
Google Chrome or Microsoft Edge is installed, use an explicit supported channel for the local run:

```powershell
$env:PLAYWRIGHT_CHANNEL = "chrome"   # or "msedge"
pnpm test:e2e
Remove-Item Env:PLAYWRIGHT_CHANNEL
```

This only changes the local browser channel. CI installs and uses bundled Chromium. Record any such
environment workaround in `docs/VERIFICATION.md`; do not substitute a fake test client.

### Tests hit a real API unexpectedly

Unit tests must seed TanStack Query or inject a fake `fetch` implementation. They must never depend on
a running dev server. E2E tests are the only browser tests allowed to use the real API.

## Security rules for contributors

- Never add a default user, password, bootstrap administrator, or development auth bypass.
- Never commit `.env`, database dumps, tokens, or private keys.
- Never put infrastructure credentials in browser code or Vite environment variables.
- Do not swallow exceptions; log server-side details and return safe generic details.
- Do not add agent/tool/policy metrics without a real data source.
- Do not present seed data as live runtime data. The backend seed API has been removed; the Console
  still requires its future persistent-registry integration.
