# Design — Phase E.4-0 Operations Workbench Assessment

## Existing capability facts

- Agent model/API: status, tenant, revision, created/updated timestamps, lifecycle events.
- ExecutionRun model/API: tenant, agent, status, error code, provider/model, latency, timestamps; global
  list/detail.
- AgentEvent: Agent-scoped lifecycle only; no global/event-type/time-range API; no Run relation.
- Approvals: NOT_IMPLEMENTED (no table/route/schema).
- Audit: NOT_IMPLEMENTED as compliance audit; AgentEvent is not a full audit trail.
- Overview loads only Agent pages already fetched; not a tenant total.
- Global Runs API has status/Agent/cursor filters but no time range or aggregate.

## Metric rules

- Total/status Agent counts and Run counts require all pages or a server aggregate.
- Historical metrics require a 7/30-day server filter; current APIs lack it.
- Success rate denominator is terminal Runs only:
  `succeeded / (succeeded + failed)`. Unknown is a failed error-code subset, shown separately; queued
  and running are excluded.
- P95 requires server percentile and sample size.
- Approvals/Audit metrics are unavailable and must not be rendered as zero.
- Long-running threshold and retention/SLA are product decisions.

## Recommended E.4-1 architecture

Option C staged:

1. Add a minimal tenant-scoped summary endpoint (`GET /api/v1/operations/summary?window=7d|30d`) using
   existing tables and RLS. No migration expected.
2. Build the Console Operations Overview from the summary plus existing `/runs` for drill-down/attention.
3. Do not implement Approvals/Audit/global activity timeline until their backend domains exist.

Frontend-only aggregation is rejected for the primary dashboard because it is unbounded, has no server
time range, and makes kpi values dependent on page traversal. It may be acceptable only as an explicitly
labeled small-data demo.

## E.4-1 acceptance

- Every KPI names API, field, formula, time range and denominator.
- Tenant totals are not derived from one page.
- Unknown/before-dispatch are separate from ordinary failure.
- No Approval/Audit numbers without APIs.
- Existing TenantContext/RLS/RBAC are preserved.
- Loading/error/empty/time-range/tenant-switch states are tested.
