# Design — Phase E.3-2 Console Global Runs Workbench & Idempotent Execution

## Context

The Console uses React 19, React Router 7, TanStack Query, and the `@eaos/api-client` package. The
E.3-1 backend already provides the tenant-scoped list/detail endpoints; no backend change is required.

## Decisions

### API client and idempotency

`executeAgent` accepts an optional `ExecutionRequestOptions.idempotencyKey` and sets:

```http
Idempotency-Key: <key>
```

The key is generated at the explicit UI action boundary using `crypto.randomUUID()`, stored in the
mutation variables, and therefore reused if the same logical mutation is transported again. The key is
not rendered or logged. A successful request ends the operation; a later explicit click creates a new
key. No automatic retry is added.

The shared `auth-fetch` layer includes `/api/v1/runs` in its tenant-scoped allowlist so global runs
requests receive `X-Tenant-ID`; no request supplies a tenant from client state.

### Global Runs workbench

`RunsTracesPage` uses `useRunsQuery` against `/api/v1/runs` with Agent/status filters and a cursor
history stack. Filter changes reset cursor and history. Previous/next navigation uses only the current
page's `next_cursor` and stored prior cursors. Query keys include tenant ID, Agent, status, and cursor,
so a tenant switch cannot reuse a prior tenant's result set. The page remounts under a tenant-keyed
component to reset filter/cursor state.

### Detail route

`/runs/:runId` loads `useRunQuery` against `/api/v1/runs/{run_id}`. Direct link and refresh work. The
detail component is shared with Agent execution history and displays the existing ExecutionRun fields
only; no backend field is added.

### Outcome semantics

`execution_interrupted_before_dispatch` and `execution_interrupted_outcome_unknown` are existing
`failed` error codes, not new statuses. The UI maps them to warning labels and explicit notices.
Unknown outcome never shows as ordinary failure and has no automatic retry. Agent-page execution
checks loaded prior runs; if an unknown outcome exists, a confirm dialog gates the new operation. Cancel
does not call the API.

### Tenant and RBAC

The global calls use the existing `agent:read` backend permission. No role-name permission guessing is
added. 403 responses use the existing `ApiError`/`presentError` path. Tenant query keys and remount
prevent stale cross-tenant UI data.
