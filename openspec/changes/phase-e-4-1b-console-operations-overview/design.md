# Design — Phase E.4-1B Console Operations Overview

## API integration

Add typed schemas/method:

```text
packages/api-client/src/schemas.ts
  operationsSummarySchema / envelope / trend / run / agent summaries
packages/api-client/src/client.ts
  getOperationsSummary(window)
```

The frontend mirrors the E.4-1A Pydantic contract exactly. No fields are invented.

Queries:

```text
queryKeys.operationsSummary(tenantId, window)
useOperationsSummaryQuery(window)

queryKeys.recentRuns(tenantId)
useRecentRunsQuery()
```

- Tenant ID and window are both in the summary key.
- Recent Runs uses the existing `/runs` first page (`page_size=6`) only for a latest-Runs list; it is
  never used for KPI calculation.
- Manual Refresh calls both query refetches.
- No full-page pagination loops.

## Page structure

- Page header: Agent Operations, tenant, current-state vs window explanation, last refreshed, 7/30d
  control, refresh.
- KPI row (3x2 responsive):
  Total Agents, Active Agents, Total Runs, Success Rate, Failed Runs, Unknown Outcome.
- Secondary pulse: queued, running, before-dispatch, draft, disabled, archived.
- Execution trend: server-provided UTC daily buckets, total/succeeded/failed/unknown, exact tooltip
  values, zero buckets retained.
- Operational attention: summary counts only; generic Global Runs link; no fake rows and no claim of
  exact unknown filtering.
- Recent Runs: latest real Runs; direct Run detail links; explicitly not an activity/audit timeline.
- Quick navigation: existing `/agents` and `/runs` only.

## Data rules

- Agent counts are current state.
- Run/KPI/trend values come only from the summary API.
- Null success rate renders `—`; zero renders `0`.
- Unknown Outcome stays inside Failed but is a separate prominent metric.
- Before-dispatch is separate and also inside Failed.
- Success-rate explanation always names `Succeeded / (Succeeded + Failed)` and excludes queued/running.
- No Approvals/Audit/P95 UI.

## States

- Loading: stable KPI/chart skeleton, not a blank page.
- Summary error: ErrorState with retry; no stale KPI content.
- Empty tenant: zero KPIs plus explanatory empty state and Agent Registry action.
- Recent Runs may fail independently; it shows a compact error without affecting KPI.
- Tenant switch produces a new key and skeleton; old tenant KPI is not rendered.

## Tests

- API client contract/request parameter.
- Operations presentation formatting.
- Overview KPI, trend, attention, recent Runs, window switch, refresh, error/retry, empty, and tenant
  switch.
- Playwright real-auth dashboard and 30-day switch; screenshots desktop/mobile.
