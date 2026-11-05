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

This starts PostgreSQL, Redis, and OPA, waits for health, applies Alembic migrations, and runs Uvicorn
with reload on port 8000.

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

The API container applies migrations on start. The Console container serves the production bundle via
Nginx and proxies `/api` to the API.

## Environment variables

| Variable                                                              | Default                    | Purpose                                           |
| --------------------------------------------------------------------- | -------------------------- | ------------------------------------------------- |
| `ENVIRONMENT`                                                         | `development`              | `development`, `test`, `staging`, or `production` |
| `LOG_LEVEL`                                                           | `INFO`                     | Python log verbosity                              |
| `POSTGRES_HOST`                                                       | `127.0.0.1`                | Database host                                     |
| `POSTGRES_PORT`                                                       | `5432`                     | Database port                                     |
| `POSTGRES_DB`                                                         | `enterprise_agent_os`      | Database name                                     |
| `POSTGRES_USER`                                                       | `eaos`                     | Database user                                     |
| `POSTGRES_PASSWORD`                                                   | required                   | Local generated secret in `.env`                  |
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
uv run --directory backend alembic upgrade head
uv run --directory backend alembic current
uv run --directory backend alembic downgrade -1  # local development only
```

The Phase 1-A revision is `0001_initial_tenancy`. It creates the three tenancy tables and the reserved
membership RLS policy. It contains no seed rows.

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
