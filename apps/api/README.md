# `apps/api` — deployable API boundary

This directory is the deployment wrapper for the FastAPI service. The implementation lives in
`backend/app` so that migrations, tests, repository interfaces, and services stay together.

- `Dockerfile` builds the Phase 1-A API image from the repository root context.
- `entrypoint.sh` applies Alembic migrations and starts Uvicorn as the unprivileged `eaos` user.

For local development, do not build this container on every change:

```powershell
pnpm backend:dev
```

For the optional containerized stack:

```powershell
docker compose --profile app up -d --build
```
