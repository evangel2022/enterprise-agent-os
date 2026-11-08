# EAOS Stage 6.0-D.0 — Agent Runtime Capability Review

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `855028cd12918d5f3fea4ec1bd6681686814e917`
- **Mode:** directed read-only source review and decision
- **Report:** new only
- **Implementation:** NOT AUTHORIZED / NOT PERFORMED

Labels used below:

- **FACT** — directly proven by current source/test.
- **INFERENCE** — judgement based on facts.
- **TODO** — not verified or not implemented.

## 1. Worktree Snapshot

Before this report:

```text
Branch: master
HEAD: 855028cd12918d5f3fea4ec1bd6681686814e917
Modified: 66
Tracked deletions: 2
Untracked status entries: 195
Untracked files: 204
```

The worktree remains dirty/untracked from previous stages. No reset, clean, checkout, stash,
database, migration, or source modification was performed.

## 2. Executive Decision

**FACT:** There is no Agent execution API, no execution/run data model, and no LLM, tool, or MCP
runtime in the current application source.

**INFERENCE:** The current product surface is an Agent Registry plus lifecycle/audit management. It
cannot execute an Agent or call an external tool.

**DECISION:** Option C — build a new minimal Runtime, preceded by a minimal Execution Run persistence
layer.

This is not Option A because there is no runtime to reuse.
This is not Option B because there is no existing LLM or tool invocation layer to wrap.

## 3. Execution Entry Check

### FACT — current API routes

`backend/app/api/router.py` mounts only:

```text
public_router:  health
protected_router: me, agents
```

`backend/app/api/routes/agents.py` exposes:

```text
GET    /api/v1/agents
GET    /api/v1/agents/{agent_id}
POST   /api/v1/agents
PATCH  /api/v1/agents/{agent_id}
POST   /api/v1/agents/{agent_id}/activate
POST   /api/v1/agents/{agent_id}/disable
POST   /api/v1/agents/{agent_id}/archive
POST   /api/v1/agents/{agent_id}/restore
GET    /api/v1/agents/{agent_id}/events
```

There is **no**:

```text
POST /api/v1/agents/{id}/execute
POST /api/v1/runs
GET  /api/v1/runs
```

### FACT — the Events endpoint is not execution

`GET /agents/{id}/events` returns `AgentEventResponse` rows for Agent lifecycle/audit history:

- created
- updated
- activated
- disabled
- archived
- restored

It does not run an Agent, call a model, or invoke a tool.

### FACT — Console explicitly disables execution

`apps/console/src/pages/agent-detail-page.tsx` contains:

```text
<Button disabled aria-label="Run agent — not implemented">
Agent runtime execution is not implemented.
```

`apps/console/src/pages/runs-traces-page.tsx` is a `PlannedModulePage`:

```text
There is no agent runtime, trace store, span pipeline, or execution history in this release.
```

### FACT — OpenAPI test expectations

`backend/tests/test_agent_api.py` expects only the registry paths, including lifecycle/events. No
execute/run path is expected.

### Conclusion

```text
EXECUTION_ENTRY_IDENTIFIED = NO
```

## 4. Execution Data Model Check

### FACT — current persisted models

`backend/app/domain/models.py` declares:

```text
Tenant
User
TenantMembership
Agent
AgentEvent
```

No `ExecutionRun`, `AgentRun`, `Run`, `Task`, or equivalent model exists.

### Required table capability matrix

| Capability | Status | Evidence |
|---|---|---|
| execution/runs table | **MISSING** | no run class/table in `models.py`; no 0008 migration |
| input storage | **MISSING** | Agent config exists, but no run input |
| output storage | **MISSING** | no run output |
| queued/running/succeeded/failed | **MISSING** | no run status enum/table |
| started_at / completed_at | **MISSING** | only Agent/AgentEvent timestamps |
| error/result | **MISSING** | no run error/result columns |
| agent_id / tenant_id / actor_user_id | **MISSING** | only AgentEvent has actor/tenant/agent IDs |
| request_id / trace_id | **MISSING** for runs | AgentEvent has request_id; no run trace_id |
| repository | **MISSING** | no execution repository |
| migration/index | **MISSING** | migrations end at `0007_agent_rls_grants` |

`AgentEvent` is lifecycle audit, not execution history. Its unique key is
`(tenant_id, agent_id, revision)`, which is tied to Agent revisions and cannot represent multiple
runs at the same revision.

## 5. Runtime Capability Matrix

| Capability | Status | Evidence |
|---|---|---|
| LLM Provider abstraction | **MISSING** | no provider/client/model interface in backend |
| Model invocation service | **MISSING** | no model client dependency or service |
| Agent execution loop | **MISSING** | no execute method in `AgentService` |
| Tool Registry | **MISSING** | no registry; config only stores `declared_tools` names |
| MCP Client / Gateway | **MISSING** | no MCP client/server code; Console copy explicitly deferred |
| Timeout / cancellation | **MISSING** | no run execution path to apply it |
| Execution logs / events | **PARTIAL / lifecycle only** | `AgentEvent` is lifecycle audit, not execution |
| Run status API | **MISSING** | no run routes/schemas |
| Trace/span storage | **MISSING** | no trace store or span pipeline |

### Tool/config finding

`backend/app/domain/agent_config.py` validates only:

```text
schema_version (must be 1)
tags: array of strings
declared_tools: array of strings
```

`declared_tools` is metadata. There is no resolver, credential exchange, invocation adapter, or
permission check for an actual tool call.

### Dependency finding

`backend/pyproject.toml` has FastAPI/SQLAlchemy/asyncpg/httpx/PyJWT/Redis, but no model-provider or MCP
SDK dependency. `httpx` alone is not an Agent Runtime.

### Conclusion

```text
RUNTIME_CAPABILITY_MATRIX = COMPLETE
REUSE_DECISION = C
```

## 6. Reusable Security and Audit Foundations

These are real and should be reused:

### Tenant context / RLS

- `get_tenant_context` requires authenticated principal and `X-Tenant-ID`.
- `MembershipResolver` resolves membership from the verified local user and active tenant.
- `uow.set_tenant_id` sets `eaos.tenant_id`; RLS policies use `eaos.user_id` / `eaos.tenant_id`.
- A future execution route must be registered under the protected router and must depend on
  `get_tenant_context` / `require_permission`.

### RBAC

Existing permissions:

```text
agent:read
agent:create
agent:update
agent:activate
agent:disable
agent:archive
agent:restore
audit:read
member:read
member:manage
tenant:settings:manage
```

There is **no** `agent:execute` permission. D.1 needs one new permission; D.0 does not add it.

### Agent status

`AgentStatus` is `draft/active/disabled/archived`. There is no execution precondition yet. D.1 must
allow execution only for `active`.

### Audit / request ID

- `RequestContextMiddleware` generates server-owned request IDs.
- `AgentEvent` stores actor, request_id, action, revision, occurred_at.
- No existing execution event/action exists.

### If-Match

`If-Match` is currently applied to Agent update and lifecycle mutation. There is no Run concurrency
mechanism. A run is created once; it does not need Agent revision mutation semantics. It should store
the Agent revision at execution time as an immutable snapshot.

## 7. Option Selection

### Option A — Reuse existing Runtime

**Rejected.** No execution entry, provider, model call, tool invocation, or loop exists.

### Option B — Add Run management over an existing runtime

**Rejected.** There is no existing runtime or model/tool capability to wrap.

### Option C — New minimal Runtime

**Selected.** Build the smallest real execution path, while reusing authentication, tenant context,
RBAC, RLS, and audit conventions.

The MVP runtime should be deterministic and local, not a pretend LLM or arbitrary command runner.

## 8. Stage 6.0-D.1 Minimal Scope

### Goal

Execute one active Agent once with explicit JSON input, persist a real run, return real output/error,
and show the run in Console.

### In scope

1. New `execution_runs` persistence.
2. New `agent:execute` permission (owner/admin/operator only; proposed).
3. `POST /api/v1/agents/{agent_id}/execute`.
4. `GET /api/v1/agents/{agent_id}/runs` list.
5. Deterministic local runtime adapter.
6. Console run panel and run history.
7. Real-time synchronous execution result; no background worker.
8. Audit fields: tenant, agent, actor, request_id, trace_id, timestamps, status, error.
9. RLS/grants on the new table.

### Explicitly out of scope

- External LLM provider.
- Real external tools or MCP.
- Multi-agent orchestration.
- Autonomous planning/loops.
- Background queue/scheduler.
- Arbitrary shell/command execution.
- Streaming output.
- Cost accounting/tracing spans.
- Deleting/rewriting runs.

## 9. Proposed API Contract (D.1)

### Execute

```text
POST /api/v1/agents/{agent_id}/execute
Authorization: Bearer <token>
X-Tenant-ID: <tenant uuid>
Content-Type: application/json
```

Request:

```json
{
  "input": {}
}
```

Response (synchronous MVP):

```json
{
  "data": {
    "run_id": "uuid",
    "agent_id": "uuid",
    "status": "succeeded",
    "agent_revision": 10,
    "input": {},
    "output": {},
    "error": null,
    "request_id": "server-request-id",
    "trace_id": "uuid",
    "started_at": "timestamp",
    "completed_at": "timestamp"
  },
  "meta": { "request_id": "...", "timestamp": "..." }
}
```

Errors:

```text
403 permission_denied / tenant_access_denied
404 agent_not_found
409 agent_not_active
422 invalid_execution_input
503 runtime_unavailable
```

### List runs

```text
GET /api/v1/agents/{agent_id}/runs?cursor=&page_size=
```

Response: `items`, `next_cursor`, `has_more`, same cursor pattern as Agents.

### Runtime adapter

```text
AgentRuntime.execute(
    agent,
    input,
    context
) -> RunResult
```

D.1 adapter:

```text
DeterministicEchoRuntime
```

It returns a deterministic structured result derived from the validated input and Agent identity.
It calls no model, no external tool, and no shell. This is a real local execution adapter, not a
fabricated LLM result. If a real LLM is required, a provider adapter is a separate later delivery.

## 10. Proposed Persistence (D.1)

New migration (required if runs are persisted):

```text
0008_execution_runs
```

Suggested table:

```text
execution_runs
  id                 uuid primary key
  tenant_id          uuid not null fk tenants
  agent_id           uuid not null
  actor_user_id      uuid not null fk users
  status             check queued/running/succeeded/failed
  input              jsonb not null
  output             jsonb null
  error_code         text null
  error_message      text null
  request_id         varchar(128) not null
  trace_id           uuid not null
  agent_revision     integer not null
  started_at         timestamptz null
  completed_at       timestamptz null
  created_at         timestamptz not null
```

Constraints/indexes:

- composite FK `(tenant_id, agent_id)` to `agents(tenant_id, id)`.
- indexes on `(tenant_id, created_at desc)`, `(tenant_id, agent_id, created_at desc)`.
- check `completed_at >= started_at` when both present.
- no DELETE policy for runtime role.
- RLS policy mirrors Agents: active membership + active tenant + matching tenant GUC.
- `eaos_app` SELECT/INSERT/UPDATE only on approved columns; no DELETE.

**Migration is genuinely necessary** for persistent execution history. An in-memory-only run would not
satisfy audit/restart requirements and is not recommended.

## 11. Console (D.1)

- Agent detail Run button becomes enabled only for `active` Agents.
- Run panel accepts JSON input; client validates JSON object and sends it as `input`.
- Show queued/running/succeeded/failed status; for synchronous MVP, final state normally.
- Display `output` or structured `error`.
- Display `request_id`, `trace_id`, revision, timestamps.
- Add run history list under Agent detail or replace `/runs` placeholder with real tenant-scoped runs.
- All Query keys include `tenantId` and `agentId`.
- No client-side status fabrication; status comes from API.
- Permission failure is displayed as API error.

## 12. Risks and Deferrals

| Risk | Impact | Mitigation |
|---|---|---|
| No LLM provider | Echo runtime is not AI reasoning | Explicitly label deterministic runtime; add provider later |
| MCP/tools absent | No external action | Keep `declared_tools` metadata only; no fake tool calls |
| New migration/RLS | Schema/grant risk | Follow 0007 pattern; add DB tests |
| Synchronous execution | Request timeout for long runs | Timeout + explicit failed run; async later |
| No trace/span pipeline | `trace_id` is correlation only | Do not claim distributed tracing |
| No run cancellation | Cannot cancel in-flight work | Defer; document |
| RBAC addition | Permission policy scope | Add `agent:execute` to owner/admin/operator only |
| Agent revision snapshot | Run must not silently follow later edits | Persist `agent_revision` at execution time |

## 13. Acceptance

```text
SOURCE_REVIEW = PASS
EXECUTION_ENTRY_IDENTIFIED = NO
RUNTIME_CAPABILITY_MATRIX = COMPLETE
REUSE_DECISION = C
D_1_SCOPE_DEFINED = YES
SOURCE_FILES_MODIFIED = 0
CONFIG_FILES_MODIFIED = 0
DATABASE_CHANGED = NO
MIGRATIONS_ADDED = 0
```

No source, test, config, database, or migration file was modified. This report is the only new file.

## 14. Next Step

Approve Option C and the D.1 scope above. Implementation should start with the `execution_runs`
migration/model/service + `DeterministicEchoRuntime`, then API, then Console. A real LLM/MCP runtime
must be a separate approved stage.
