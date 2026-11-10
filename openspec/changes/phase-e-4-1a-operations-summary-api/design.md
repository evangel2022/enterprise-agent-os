# Design — Phase E.4-1A Tenant-scoped Operations Summary API

## Endpoint

```http
GET /api/v1/operations/summary?window=7d|30d
```

- Default `window=7d`.
- Permission: `agent:read`.
- Existing `X-Tenant-ID`, MembershipResolver, RequestUnitOfWork, and RLS.
- `window_start <= created_at < window_end` in UTC.
- Agent counts are current-state, not windowed.

## Response contract

```text
generated_at: datetime (timezone-aware)
window: "7d" | "30d"
window_start: datetime
window_end: datetime
agents: {
  draft, active, disabled, archived, total
}
runs: {
  total, queued, running, succeeded, failed,
  unknown_outcome, before_dispatch_interrupted, other_failed,
  terminal_total, success_rate, failure_rate, rate_denominator
}
trend: [{
  date: "YYYY-MM-DD",
  total, succeeded, failed,
  unknown_outcome, before_dispatch_interrupted
}]
```

`unknown_outcome` and `before_dispatch_interrupted` are subsets of `failed`, not additional statuses.
`other_failed = failed - unknown_outcome - before_dispatch_interrupted`.

Rates:

```text
terminal_total = succeeded + failed
success_rate = succeeded / terminal_total
failure_rate = failed / terminal_total
rate_denominator = "succeeded + failed"
```

When `terminal_total == 0`, both rates are `null`.

## Aggregates

Repository:

```text
backend/app/repositories/operations_repository.py
```

Database-side queries:

1. `agents` grouped by status for current tenant.
2. `execution_runs` grouped by status within `[window_start, window_end)`, with `FILTER` counts for the
   two exact error codes.
3. `execution_runs` grouped by UTC date (`date_trunc('day', created_at AT TIME ZONE 'UTC')`) with the
   same exact-code filters.

No Run rows are loaded into Python for grouping. Empty UTC calendar days are inserted by the service
from the query's date range; bucket totals reconcile with the Run total.

## Architecture

```text
routes/operations.py
  -> OperationsSummaryService
  -> OperationsRepository
  -> RequestUnitOfWork session / tenant context
```

No direct SQL in the route; no admin/BYPASSRLS connection. All queries include explicit `tenant_id`.

## Out of scope

No migration/index, P50/P95, provider/model grouping, Approval/Audit, unified timeline, long-running
policy, Console changes, or new infrastructure.
