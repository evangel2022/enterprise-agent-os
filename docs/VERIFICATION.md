# Verification Record

**Date:** 2026-11-05  
**Host:** Windows (PowerShell 7), Docker Desktop Linux engine  
**Scope:** Enterprise Agent OS Phase 1-A  
**Method:** Every result below comes from commands executed against this repository. Raw API,
infrastructure, and migration evidence is preserved under `docs/evidence/`.

**Result:** PASS on all required Phase 1-A acceptance gates; scope limits and environment
workarounds are stated explicitly below.

## Toolchain

| Tool                         | Observed version                                           |
| ---------------------------- | ---------------------------------------------------------- |
| Node.js                      | 26.13.0                                                    |
| pnpm                         | 12.9.1                                                     |
| Python (backend environment) | CPython 3.12.13 via uv                                     |
| uv                           | 0.12.3                                                     |
| Docker Engine                | 29.9.2                                                     |
| Docker Compose               | v5.6.1                                                     |
| PostgreSQL image             | `postgres:16-alpine` (content digest recorded in evidence) |
| Redis image                  | `redis:7.4-alpine` (content digest recorded in evidence)   |
| OPA                          | 1.22.0 (content digest recorded in evidence)               |
| Browser for Playwright       | Google Chrome 156.0.8078.74                                |

## Root-cause environment note

Two external network limitations were encountered and handled without faking results:

1. **Docker Hub was unreachable from this host.** PostgreSQL and Redis were pulled from the same
   official images through Docker's Public ECR mirror; OPA 1.22.0 was pulled through a reachable
   registry mirror. Each image was retagged to the official reference used by `docker-compose.yml`.
   Content digests are in `docs/evidence/image-digests.txt`. The Compose configuration itself remains
   portable and uses official image references.
2. **Playwright's bundled-Chromium CDN download stalled at 0%.** The actual browser suite was executed
   with the installed Google Chrome channel using `PLAYWRIGHT_CHANNEL=chrome`. CI continues to install
   bundled Chromium and does not set this override.

Neither workaround uses a mock, a fake health endpoint, or an artificial pass.

## 1. Live infrastructure

Command:

```powershell
docker compose up -d --wait postgres redis opa
docker compose ps
```

Result: all three services started and reported **healthy**.

```text
enterprise-agent-os-opa-1        openpolicyagent/opa:1.22.0   Up (healthy)   127.0.0.1:8181->8181/tcp
enterprise-agent-os-postgres-1   postgres:16-alpine          Up (healthy)   127.0.0.1:5432->5432/tcp
enterprise-agent-os-redis-1      redis:7.4-alpine            Up (healthy)   127.0.0.1:6379->6379/tcp
```

Direct checks:

```text
PostgreSQL: SELECT_1=1
Redis:      PONG
OPA:        HTTP 200, body {}
```

Raw evidence: `docs/evidence/compose-ps.txt`, `postgres-select1.txt`, `redis-ping.txt`,
`opa-health.txt`.

## 2. Database migration

Commands:

```powershell
uv run --directory backend alembic upgrade head
uv run --directory backend alembic current
```

Result:

```text
0001_initial_tenancy (head)
```

The migration was also downgraded and reapplied after a check-constraint naming correction, proving
the downgrade path executes. Introspection against PostgreSQL 16 shows:

- exactly three application tables: `tenants`, `users`, `tenant_memberships` (plus
  `alembic_version`);
- every application table has a UUID primary key and timezone-aware `created_at` / `updated_at`;
- foreign keys and unique constraints are present;
- `tenant_memberships` has `UNIQUE(tenant_id, user_id)`;
- row-level security is **enabled and forced** on `tenant_memberships`;
- policy `tenant_memberships_tenant_isolation` uses the reserved `eaos.tenant_id` setting;
- no rows exist in `tenants`, `users`, or `tenant_memberships` (no default admin/backdoor).

Raw evidence: `docs/evidence/migration-tables.txt`, `migration-columns.txt`,
`migration-constraints.txt`, `rls-policy.txt`, `rls-flags.txt`, `alembic-current.txt`.

## 3. Live API responses

Commands:

```powershell
curl.exe -H "X-Request-ID: verification-health-001" http://127.0.0.1:8000/api/v1/health
curl.exe http://127.0.0.1:8000/api/v1/health/ready
curl.exe http://127.0.0.1:8000/api/v1/agents
```

### Liveness — HTTP 200

```json
{
  "data": {
    "status": "ok",
    "service": "enterprise-agent-os-api",
    "version": "0.1.0",
    "environment": "development",
    "timestamp": "2026-11-05T04:51:19.571648Z"
  },
  "meta": {
    "request_id": "verification-health-001",
    "timestamp": "2026-11-05T04:51:19.571648Z"
  }
}
```

The supplied safe correlation ID is echoed in both the body and `X-Request-ID`. `Cache-Control:
no-store` and `X-Content-Type-Options: nosniff` were observed.

### Readiness — HTTP 200

All probes passed against real services:

```json
{
  "data": {
    "status": "ready",
    "checks": [
      {
        "name": "postgresql",
        "status": "up",
        "latency_ms": 508.78,
        "detail": "PostgreSQL accepted a SELECT 1 query."
      },
      {
        "name": "redis",
        "status": "up",
        "latency_ms": 478.52,
        "detail": "Redis replied to PING."
      },
      {
        "name": "opa",
        "status": "up",
        "latency_ms": 477.97,
        "detail": "OPA health endpoint returned HTTP 200."
      }
    ]
  }
}
```

The first probe set includes initial connection establishment; subsequent recorded probes were
approximately 19–31 ms. Raw: `docs/evidence/readiness.json`.

### Readiness failure mode — HTTP 503 while OPA was stopped

`docker compose stop opa` was executed, then the endpoint was requested:

```json
{
  "error": {
    "code": "dependencies_not_ready",
    "message": "One or more required dependencies are unavailable.",
    "details": {
      "status": "not_ready",
      "checks": [
        { "name": "postgresql", "status": "up" },
        { "name": "redis", "status": "up" },
        { "name": "opa", "status": "down", "latency_ms": 2020.37 }
      ]
    }
  }
}
```

With OPA still down, liveness remained HTTP 200 with `status: ok`. OPA was restarted, reached healthy,
and readiness returned HTTP 200 / `ready` again. Raw:
`docs/evidence/readiness-degraded.json`, `liveness-while-degraded.json`, `readiness-recovered.json`.

### Seed inventory — HTTP 200

`GET /api/v1/agents` returned `registry_total=6`, `source=seed`, and the first record
`Customer Support Triage`. Raw: `docs/evidence/agents.json`.

## 4. Automated tests and static analysis

### Backend

| Command                                            | Result                         |
| -------------------------------------------------- | ------------------------------ |
| `uv run --directory backend ruff check .`          | **All checks passed**          |
| `uv run --directory backend ruff format --check .` | **38 files already formatted** |
| `uv run --directory backend pytest -q`             | **22 passed**                  |

pytest covers configuration validation, unified success/error envelopes, request-ID behavior,
validation normalization, non-leaking 500s, live readiness response shape, read-only agent API, seed
parsing, repository persistence, membership uniqueness, tenancy access rules, and reserved tenant
context.

### Frontend

| Command             | Result                                     |
| ------------------- | ------------------------------------------ |
| `pnpm format:check` | **All matched files use Prettier style**   |
| `pnpm lint`         | **Passed with 0 warnings**                 |
| `pnpm typecheck`    | **Passed** for api-client, ui, and console |
| `pnpm test`         | **4 test files, 16 tests passed**          |
| `pnpm build`        | **Production build passed**                |

Vitest covers URL/filter logic, typed API contract parsing (including 503 decomposition and malformed
payloads), shared states, Agents filtering interactions, Agent Detail tools/copy interaction, and
explicit Policies not-implemented messaging. The production build is route-split; direct app entry
chunks are code-split and the Overview/Recharts chunk is separate.

### Playwright E2E

Executed against the real Vite Console, real Uvicorn API, and real PostgreSQL/Redis/OPA containers:

```powershell
$env:PLAYWRIGHT_CHANNEL = "chrome"
pnpm --filter @eaos/console exec playwright test
```

Result: **6 passed** (1 worker, Chrome channel) in 8.9 seconds on the final full-suite run. Covered:

1. Overview loads live readiness and Recharts distribution.
2. Agent search → filter → detail → declared tools.
3. Policies is explicitly not implemented with no fabricated data.
4. Mobile drawer navigation, keyboard focus, and real Reduce Motion preference.
5. Skip-to-content keyboard path.
6. Actual screenshot capture from all implemented surfaces.

The narrow-viewport screenshot test also asserts the document has no horizontal overflow at 390 px.
Raw Playwright HTML report is in `apps/console/playwright-report/` after a run.

## 5. Screenshots

Generated by Playwright from the running application:

- `docs/screenshots/overview.png`
- `docs/screenshots/agents.png`
- `docs/screenshots/agent-detail.png`
- `docs/screenshots/overview-mobile.png`

The screenshots show only implemented functionality. Planned modules are documented separately and
were not staged to imply they are real.

## 6. Optional container images

Both images were built successfully with:

```powershell
docker compose --profile app build
```

Then the full stack was started and smoke-tested with real dependencies:

```powershell
docker compose --profile app up -d --wait
```

Observed container state:

```text
enterprise-agent-os-api-1        enterprise-agent-os-api       Up (healthy)   127.0.0.1:8000->8000/tcp
enterprise-agent-os-console-1    enterprise-agent-os-console   Up (healthy)   127.0.0.1:5173->80/tcp
enterprise-agent-os-postgres-1   postgres:16-alpine            Up (healthy)
enterprise-agent-os-redis-1      redis:7.4-alpine              Up (healthy)
enterprise-agent-os-opa-1        openpolicyagent/opa:1.22.0    Up (healthy)
```

Smoke-test evidence:

- containerized API readiness: HTTP 200, PostgreSQL/Redis/OPA all up;
- Console: HTTP 200 from Nginx, 875-byte SPA shell;
- Nginx API proxy at `/api/v1/health/ready`: HTTP 200, `status=ready`;
- Console `/healthz`: HTTP 200, body `ok`;
- Container headers include CSP, X-Frame-Options, nosniff, no-referrer, Permissions-Policy;
- API container startup log shows the Alembic migration step executed before Uvicorn;
- both app containers stopped after evidence capture (images remain available for reuse).

Raw evidence: `docs/evidence/container-readiness.json`, `container-console.headers.txt`,
`container-console.html`, `container-api-proxy.json`, `container-stack-ps.txt`.

## 7. What was not verified and why

- No authentication flow or tenant-scoped business API exists to test.
- RLS policy existence is verified; effective isolation is not claimed because the local database
  connection is the bootstrap superuser and no authenticated tenant context exists.
- No production load, penetration, compliance, or disaster-recovery testing was performed.
- Keycloak, MinIO, OpenTelemetry, Kubernetes, agent runtime, MCP, policy center, approvals, and audit
  evidence are out of Phase 1-A scope.
