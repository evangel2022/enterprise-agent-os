# Development guide

## Prerequisites

| Tool    | Version used                   | Notes                                  |
| ------- | ------------------------------ | -------------------------------------- |
| Node.js | 22.12+ (verified on 26.13.0)   | `package.json` engine range            |
| pnpm    | 12.9.1                         | Declared via `packageManager`          |
| Python  | 3.12.x                         | `backend/.python-version`              |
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
Direct Access Grant disabled. Keycloak is at http://localhost:8180. Stage 3 uses this real test realm
for JWT/JWKS and `/api/v1/me` integration tests. Direct Grant is never a browser or production login
path.

```powershell
# Requires the test Keycloak and API stack to be running.
pwsh -NoProfile -File scripts/verify-oidc-api.ps1 -EnvFile .env
```

### Database role and column grants

```powershell
pwsh -NoProfile -File scripts/bootstrap-stage2.ps1
pwsh -NoProfile -File scripts/verify-db-security.ps1
```

`eaos` remains the migration/bootstrap role. `eaos_app` is a non-superuser, non-BYPASSRLS runtime role
with only column-level reads on the approved `users` identity columns; the API runtime uses it. The
manual bootstrap and real-DB verification commands above are the source of truth for role/grant changes.

### Console

```powershell
pwsh -NoProfile -File scripts/dev-console.ps1
```

Open http://127.0.0.1:5173.

### Containerized alternative

```powershell
docker compose --profile app up -d --build
docker compose --profile app logs -f api console
```

The API container starts Uvicorn only; migrations are an explicit bootstrap-role step. The Console
container serves the production bundle via Nginx and proxies `/api` to the API. Keycloak is opt-in via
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

The Phase 1-B Stage 2 identity revisions are `0002_oidc_identity_columns` and
`0003_oidc_pair_constraint`. The pair check allows both identity fields to be NULL or both to be set,
and rejects half-configured mappings. Migration execution uses the `eaos` bootstrap role. The API
entrypoint never runs Alembic.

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
uv run --directory backend pytest tests/test_agents.py -q
```

Tests set deterministic test-only environment values in `backend/tests/conftest.py`. Repository tests
use in-memory SQLite; production uses PostgreSQL through asyncpg. PostgreSQL migration and RLS are
verified against the real Docker service, not inferred from SQLite.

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

- **pytest** — config, envelope, error mapping, readiness shape, read-only agents, repository
  behavior, tenancy rules.
- **Vitest** — pure filtering and URL state, typed client parsing/error handling, shared UI states,
  Agents and Agent Detail interactions.
- **Playwright** — Overview live data, agent filtering/detail, unimplemented module honesty, mobile
  drawer and preference interaction, skip link, screenshot capture.

## CI

`.github/workflows/ci.yml` has three jobs:

1. Console lint, type-check, Vitest, build.
2. API Ruff and pytest on Python 3.12 with uv.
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
- Do not present seed data as live runtime data. Keep the seed labels intact.
