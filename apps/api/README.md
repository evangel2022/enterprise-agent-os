# `apps/api` — deployable API boundary

This directory is the deployment wrapper for the FastAPI service. The implementation lives in
`backend/app` so that migrations, tests, repository interfaces, and services stay together.

- `Dockerfile` builds the API image from the repository root context.
- `entrypoint.sh` starts Uvicorn only; it never runs Alembic. Migrations are an explicit
  bootstrap-role step (`scripts/migrate.ps1`).
- The API is an OIDC resource server: health is public and all business routes require a valid bearer
  token. The runtime database role remains `eaos_app`; see
  [`docs/architecture/IDENTITY-AUTHENTICATION.md`](../../docs/architecture/IDENTITY-AUTHENTICATION.md).

For local development, do not build this container on every change:

```powershell
pnpm backend:dev
```

For the optional containerized stack:

```powershell
docker compose --profile app up -d --build
```
