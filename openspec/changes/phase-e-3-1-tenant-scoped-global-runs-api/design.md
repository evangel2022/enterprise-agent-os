# Design — Phase E.3-1 Tenant-scoped Global Runs API

## Context

`ExecutionRunRepository` already implements tenant-scoped reads, `get_by_id`, and keyset pagination
for one Agent. The run response and cursor contracts are stable. The global endpoint can extend this
path instead of introducing a parallel query stack.

## Decisions

### 1. Repository

Extend `ExecutionRunRepository.list_page` with optional `agent_id` and `status` arguments. Always
retain `tenant_id = context.tenant_id` in the SQL. Apply filters before the existing cursor predicate,
then order by `created_at DESC, id DESC` and fetch `limit + 1` rows.

### 2. Routes

Add a dedicated `/runs` router:

```text
GET /api/v1/runs
GET /api/v1/runs/{run_id}
```

Both use `require_permission(Permission.AGENT_READ)`. The list endpoint validates `page_size` with
`Query(ge=1, le=100)` and decodes the existing cursor. The detail endpoint uses the existing
tenant-scoped `get_by_id`; both missing and foreign Run IDs return the same `run_not_found` 404.

### 3. Response and filtering

Reuse `ExecutionRunResponse` and `ExecutionRunListData`; no new schema. Do not add idempotency or
dispatch-internal fields to the response. `status` accepts the existing four-value enum only.

### 4. Persistence and performance

No migration. Existing indexes are used:

```text
ix_execution_runs_tenant_created
ix_execution_runs_tenant_agent_created
ix_execution_runs_status_created
ix_execution_runs_status_started
```

No index is added for status filtering in this phase. If later EXPLAIN evidence shows a problem,
record it and request a separate decision instead of silently adding an index.

### 5. Security

- Auth: existing OIDC/JWT dependency.
- Tenant: existing `X-Tenant-ID` + MembershipResolver + request UoW.
- Database: existing RLS remains the boundary; the repository repeats the tenant predicate.
- RBAC: existing `agent:read`; no new permission.
- Foreign/nonexistent Run detail is indistinguishable from a 404.
