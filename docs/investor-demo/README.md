# EAOS Investor Demo Package

This package freezes the EAOS Investor Demo path:

```text
Operations Overview
→ Agent Registry
→ Agent Lifecycle
→ Runtime Execution
→ Global Runs
→ Unknown Outcome Risk Handling
```

## Scope

This is a **real product demo** with:

- real Keycloak-authenticated Owner session;
- real Tenant-scoped Agent/Run/Event APIs;
- real lifecycle state transitions and append-only lifecycle evidence;
- real execution through the server-owned **deterministic** runtime.

There is no external LLM call in this demo. Do not describe the deterministic runtime as a live
large-language-model inference.

## Prerequisites

- Windows PowerShell 7
- Docker Desktop running
- Node.js 22.12+ and pnpm
- Python 3.13 and uv
- A configured local `.env` (never commit or paste its contents)
- An approved Owner test account in the local Keycloak test realm

The repository's `.env` is untracked and must remain private. This package contains no tokens,
passwords, or private credentials.

## Start the demo environment

Run these in separate terminals from the repository root:

```powershell
# 1. Local Keycloak test realm (if not already running)
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile keycloak up -d --wait keycloak-db keycloak

# 2. Infrastructure + migrations + API
pwsh -NoProfile -File scripts/dev-api.ps1

# 3. Console
pwsh -NoProfile -File scripts/dev-console.ps1
```

Open the Console at `http://127.0.0.1:5173` and sign in with the approved Owner test account.

The API is at `http://127.0.0.1:8000`; readiness is available at
`http://127.0.0.1:8000/api/v1/health/ready`.

## Pre-demo checks

```text
[ ] Docker Desktop is running
[ ] PostgreSQL, Redis, OPA, Keycloak and Keycloak DB are healthy
[ ] /api/v1/health/ready returns ready
[ ] Console opens and shows Platform Healthy
[ ] Owner account has Owner role in Local Agent Registry Tenant
[ ] Operations Overview shows real KPI data
[ ] Fixed demo Agent exists and is Active
[ ] Fixed demo Run exists and is succeeded
[ ] Provider label says deterministic / deterministic-echo
[ ] Global Runs filter works
```

If a service is down, do not alter provider credentials or fabricate a successful execution. Follow the
blocked-state guidance in `DEMO-DATA.md`.

### Long-idle recovery

If the host API refuses startup after Docker Desktop has been idle, check the local dependencies:

```powershell
docker compose up -d --wait postgres redis opa keycloak-db keycloak
docker exec enterprise-agent-os-postgres-1 pg_isready -U eaos -d enterprise_agent_os
```

If PostgreSQL or Keycloak is unhealthy, restarting those existing containers is an operational recovery
step only; it does not change schema or data. Then rerun `scripts/dev-api.ps1` and verify
`http://127.0.0.1:8000/api/v1/health/ready`.

## Frozen demo data

The fixed demo Agent and Run are documented in [DEMO-DATA.md](DEMO-DATA.md). The lifecycle portion can
be demonstrated with a fresh Agent created through the UI; the fixed Agent is for Overview and
successful Run demonstration.

## Related evidence

- Rehearsal report: `docs/reports/EAOS-E4-2C-INVESTOR-DEMO-REHEARSAL.md`
- Final screenshots: `docs/investor-demo/screenshots/rehearsal-final-*.png`
- Lifecycle regression: `apps/console/e2e/investor-demo.spec.ts`

## Verification commands

```powershell
pnpm --filter @eaos/console test
pnpm --filter @eaos/console typecheck
pnpm --filter @eaos/console lint
pnpm --filter @eaos/console build

$env:KEYCLOAK_TEST_USER_PASSWORD = '<provided locally>'
$env:PLAYWRIGHT_CHANNEL = 'chrome'
$env:PLAYWRIGHT_BASE_URL = 'http://127.0.0.1:4173'
pnpm --filter @eaos/console test:e2e
```

Do not put the password into a committed file, shell history, screenshot, or report.

