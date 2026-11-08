# EAOS Stage 6.0-D.1 — Deterministic Agent Execution MVP

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `855028cd12918d5f3fea4ec1bd6681686814e917`
- **Report mode:** implementation + real runtime verification
- **Runtime:** deterministic local only; no LLM/MCP/external tools

Labels: **FACT**, **INFERENCE**, **TODO**.

## 1. Baseline and Worktree

### Before implementation

```text
Branch: master
HEAD: 855028cd12918d5f3fea4ec1bd6681686814e917
Modified: 66
Tracked deletions: 2
Untracked status entries: 195
Untracked files: 204
```

### After implementation

```text
Modified: 68
Tracked deletions: 2
Untracked status entries: 207
Untracked files: 218
```

Existing dirty/untracked work from earlier stages was preserved. No reset, clean, checkout, or stash was
executed. `.env` was not modified.

## 2. Migration and Database Changes

**FACT:** Alembic started at `0007_agent_rls_grants`, not directly at `0008`.

Created and applied:

```text
0008_execution_runs
0009_exec_ts_grants
0010_exec_run_insert_grant
```

Current dev DB head:

```text
0010_exec_run_insert_grant (head)
```

`0008` creates:

```text
execution_runs
  id, tenant_id, agent_id, agent_revision, actor_user_id,
  request_id, trace_id, status, input, output, error,
  created_at, started_at, completed_at
```

Includes:

- composite tenant/agent FK to `agents(tenant_id,id)`;
- actor FK to `users`;
- status/terminal-payload/timestamp checks;
- indexes on `(tenant_id,created_at)` and `(tenant_id,agent_id,created_at)`;
- RLS SELECT/INSERT/UPDATE policies;
- no DELETE policy;
- immutable input/identity trigger;
- runtime role grants.

`0009` grants nullable `started_at`/`completed_at` INSERT privileges. The first real execute failed at
this boundary because the ORM INSERT includes those nullable columns.

`0010` grants table-level INSERT. **FACT:** PostgreSQL rejected the column-privilege-only insert with
`permission denied for table execution_runs`; RLS policies and the immutable trigger remain in force.
This is a broader grant than the column grants and is recorded as a known least-privilege compromise.

**FACT:** schema and data changed in the dev DB; no production DB was touched.

## 3. Files Added / Modified

### Backend

```text
backend/app/domain/models.py
backend/app/domain/pagination.py
backend/app/api/pagination.py
backend/app/api/router.py
backend/app/api/routes/execution.py
backend/app/core/rbac.py
backend/app/repositories/execution_run_repository.py
backend/app/runtime/__init__.py
backend/app/runtime/base.py
backend/app/runtime/deterministic.py
backend/app/schemas/execution_runs.py
backend/app/services/execution_service.py
backend/migrations/versions/20261108_0008_execution_runs.py
backend/migrations/versions/20261108_0009_exec_ts_grants.py
backend/migrations/versions/20261108_0010_exec_run_insert_grant.py
backend/tests/test_execution_runtime.py
backend/tests/test_rbac.py
backend/tests/test_tenancy.py
backend/tests/test_agent_api.py
```

### Console/API client

```text
packages/api-client/src/schemas.ts
packages/api-client/src/index.ts
packages/api-client/src/client.ts
apps/console/src/lib/queries.ts
apps/console/src/pages/agent-detail-page.tsx
apps/console/src/pages/runs-traces-page.tsx
apps/console/src/lib/api-client.test.ts
apps/console/src/pages/agents-page.test.tsx
```

**SOURCE_CHANGES = 27** files.

## 4. RBAC

**FACT:** added one permission:

```text
agent:execute
```

Role mapping:

```text
owner     yes
admin     yes
operator  yes
auditor   no
viewer    no
```

RBAC registry tests updated from 11 to 12 permissions. Backend authorization remains the
`require_permission(Permission.AGENT_EXECUTE)` dependency. Frontend visibility is not authority.

## 5. API Contract

### Execute

```text
POST /api/v1/agents/{agent_id}/execute
Authorization: Bearer <token>
X-Tenant-ID: <tenant uuid>
Content-Type: application/json

{"input":{"message":"Hello EAOS"}}
```

Checks:

1. bearer authentication;
2. tenant context via `X-Tenant-ID`;
3. `MembershipResolver`;
4. active membership and active tenant;
5. Agent belongs to tenant via tenant-scoped `AgentService`;
6. Agent status must be `active`;
7. `agent:execute`;
8. `input` must be a JSON object.

Success response is a persisted run:

```text
id, tenant_id, agent_id, agent_revision, actor_user_id,
request_id, trace_id, status, input, output, error,
created_at, started_at, completed_at
```

Runtime failure returns HTTP 200 with a persisted failed run, not a fabricated success.
Operational errors:

```text
401 authentication
403 tenant/permission denial
404 Agent not found
409 Agent not active
422 invalid input/filter
500 unexpected persistence failure
```

### History

```text
GET /api/v1/agents/{agent_id}/runs?page_size=&cursor=
```

- `agent:read` required.
- tenant-scoped.
- Agent ownership checked first.
- cursor pagination with stable `created_at DESC, id DESC`.
- page size 1..100.

## 6. Runtime Implementation

**FACT:** `DeterministicEchoRuntime` is a local Python adapter:

```text
message = input["message"] if supplied
```

Output:

```json
{
  "runtime": "deterministic-echo",
  "message": "Hello EAOS",
  "agent_id": "<uuid>",
  "agent_revision": 11,
  "result": "Execution completed successfully"
}
```

- no network;
- no LLM;
- no MCP;
- no tools;
- no shell;
- no arbitrary file access;
- deterministic.

Invalid `message` type raises `RuntimeExecutionError(code="invalid_runtime_input")`.

## 7. Run State and Transaction Persistence

**FACT:** `ExecutionRunStore` uses short independent sessions, each with transaction-local
`eaos.user_id` and `eaos.tenant_id`:

```text
1. create queued + commit
2. mark running + commit
3. execute runtime
4. success -> save output/completed_at + commit
   failure -> save structured error/completed_at + commit
```

The run creation is not inside the request UoW's final transaction. A runtime failure therefore leaves
a real `failed` run. The API does not raise away the run.

Observed failure run:

```text
b0af58ae-6cf8-4736-8607-8140f5fcea70 | failed | invalid_runtime_input
```

## 8. Tests

```text
Console: 54 passed / 0 failed
Backend: 55 passed / 0 failed
Total:   109 passed / 0 failed

Ruff:     PASS
Console lint: PASS
Typecheck: PASS
Build: PASS
```

Backend tests cover deterministic runtime, invalid runtime input, request schema, RBAC, tenancy, and
OpenAPI route registration. Real PostgreSQL verification was performed separately (below).

## 9. Real PostgreSQL / RLS Verification

**FACT:** RLS was verified as the actual runtime role `eaos_app`:

```text
without GUCs                = 0 visible rows
correct eaos.user_id/tenant = 3 visible runs
wrong tenant                = 0 visible runs
```

This confirms the `execution_runs` SELECT policy and tenant GUC boundary.

**FACT:** transaction persistence was verified with live API calls:

```text
2230504c-5f5e-4bbe-865d-814d902149cf | succeeded | revision 11
b0af58ae-6cf8-4736-8607-8140f5fcea70 | failed    | revision 11
08b4fdee-81b0-470f-83d8-99d6879d4c37 | succeeded | revision 11
```

The failed execution was persisted despite the runtime exception.

## 10. Real Chrome Verification

Actual operation:

```text
Login
-> tenant discovery
-> Agents
-> Stage 6 C2 Updated Agent
-> Execute (active, revision 11)
-> input {"message":"Hello EAOS"}
-> succeeded Run 08b4fdee-81b0-470f-83d8-99d6879d4c37
-> Runs tab: 3 real records
-> Run detail
-> Logout
```

Browser evidence:

```text
Active Execute button       true
Default input               {"message":"Hello EAOS"}
Execute request             POST /api/v1/agents/.../execute
X-Tenant-ID present         true
Execution response          200, succeeded, revision 11
Run history response        200
Runs tab count              3
Run detail                  opened
Logout                      returned to login
Tenant session after logout null
```

Additional real API checks:

```text
non-active Agent execute    HTTP 409
cross-tenant runs request   HTTP 403
missing token execute       HTTP 401
invalid input array         HTTP 422
run history page_size=1     1 item, has_more=true
```

### Screenshots

![Execution result](docs/screenshots/stage6-0d1-execution.png)

[stage6-0d1-execution.png](docs/screenshots/stage6-0d1-execution.png)

![Runs page](docs/screenshots/stage6-0d1-runs-page.png)

[stage6-0d1-runs-page.png](docs/screenshots/stage6-0d1-runs-page.png)

## 11. Known Limitations

- **TODO:** No automatic recovery of a run left `queued`/`running` after process death.
- Synchronous execution only; no worker, queue, retry, or cancellation.
- Runtime is deterministic echo only; no LLM, MCP, tools, or external calls.
- Run history UI shows the first API page (up to 50); API supports cursor pagination.
- `/runs` Explorer selects from loaded Agents; there is no tenant-wide Run search by design.
- Table-level INSERT grant on `execution_runs` is broader than column-only grants; RLS and immutable
  trigger remain enforced.
- Real PostgreSQL RLS checks were executed as a live integration verification, not added to the
  standard pytest harness.
- Current dev Agent was left in `draft` at revision 13 after the non-active authorization check; the
  executed run snapshot remains revision 11.

## 12. Acceptance

```text
EXECUTION_API = PASS
DETERMINISTIC_RUNTIME = PASS
RUN_PERSISTENCE = PASS
RUN_FAILURE_PERSISTENCE = PASS
RBAC = PASS
TENANT_ISOLATION = PASS
POSTGRES_RLS = PASS
RUN_HISTORY = PASS
CONSOLE_EXECUTION = PASS
REAL_BROWSER_EXECUTION = PASS
TESTS = PASS
LINT = PASS
TYPECHECK = PASS
BUILD = PASS
MIGRATION = PASS
```

No LLM, MCP, external tool, worker, retry, cancellation, or multi-Agent runtime was added.
