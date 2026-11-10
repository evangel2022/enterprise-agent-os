# EAOS E.4-0 — Agent Operations & Governance Workbench Assessment

## 1. Executive Summary

**FACT:** EAOS currently has enough tenant-scoped data to show a credible Agent operations baseline, but
not enough server-side aggregation to build an enterprise-wide KPI dashboard directly from the
existing APIs without unbounded client-side page traversal.

**FACT:** The current Console Overview is dynamic, but its Agent counts are derived only from the pages
already loaded by `useAgentsQuery`. It is not a tenant-wide count once the Agent list exceeds one page.
The current dev database has 93 Agents, so the existing 50-item default page undercounts the tenant.

**FACT:** ExecutionRun has rich status, timestamp, provider/model, latency, and error-code data. Global
Run listing and detail already exist. However, there is no time-range query or aggregate endpoint.

**FACT:** Approval and Audit persistence/APIs do not exist. `AgentEvent` is a lifecycle event stream,
not a compliance audit record.

**INFERENCE:** E.4-1 should not compute the main dashboard by loading every Agent and Run page in the
browser. A small tenant-scoped Operations summary API is the smallest backend addition that makes every
KPI accurate, bounded, and auditable. Existing Runs APIs remain the drill-down path.

**UNKNOWN:** Expected Run volume growth, retention window, and percentile latency SLA are not defined
by repository evidence. These are product/CTO decisions.

## 2. Actual Git and Scope Baseline

At assessment time:

```text
Branch:      master
HEAD:        78bb3de3f3858afd5a15fe1f5a2ebb9af9174328
Staged:      0
Modified:    15
Untracked:   147
```

Existing E.3-1/E.3-2/E.3-2.1/E.3-2.2 worktree files and untracked reports were preserved. This assessment
makes no source, database, config, migration, or test changes. Only this report and the E.4-0 planning
OpenSpec change are added.

**FACT:** the committed HEAD contains the E.2 checkpoint. E.3-1 Global Runs and E.3-2 Console work are
currently uncommitted worktree changes. This assessment describes the **current worktree**, not only the
committed HEAD.

## 3. Backend Capability Inventory

### 3.1 Agent

**FACT — model** (`backend/app/domain/models.py::Agent`):

```text
id, tenant_id, slug, name, description, agent_type, status,
risk_level, configuration, revision, created_by, updated_by,
created_at, updated_at, archived_at, archived_by
```

Statuses:

```text
draft | active | disabled | archived
```

**FACT — API**:

```text
GET  /api/v1/agents
GET  /api/v1/agents/{agent_id}
POST /api/v1/agents
PATCH /api/v1/agents/{agent_id}
POST /api/v1/agents/{agent_id}/activate
POST /api/v1/agents/{agent_id}/disable
POST /api/v1/agents/{agent_id}/archive
POST /api/v1/agents/{agent_id}/restore
GET  /api/v1/agents/{agent_id}/events
```

Agent list supports:

```text
status, risk_level, agent_type, page_size (1–100), cursor
```

It returns items plus `next_cursor`/`has_more`; it does **not** return aggregate counts.

**FACT — lifecycle events** (`AgentEvent`):

```text
id, tenant_id, agent_id, actor_user_id, action, from_status,
to_status, reason, revision, request_id, occurred_at, metadata
```

Actions:

```text
created | updated | activated | disabled | archived | restored
```

Events are append-only and Agent-scoped. The events endpoint requires `audit:read` and supports
`page_size` + cursor, but no global events list, no date range, no action filter, and no Run association.

**FACT — assessment-time dev snapshot:** Agent status counts:

```text
draft=32, active=36, disabled=13, archived=12 (total 93)
```

This is a read-only dev snapshot, not a product contract; subsequent E2E runs can create additional test
Agents and Runs.

### 3.2 ExecutionRun

**FACT — model** (`ExecutionRun`):

```text
id, tenant_id, agent_id, agent_revision, actor_user_id,
request_id, trace_id, status, input, output, error,
provider, model, provider_request_id,
prompt_tokens, completion_tokens, total_tokens, latency_ms,
provider_dispatched_at, idempotency_key,
created_at, started_at, completed_at
```

Statuses:

```text
queued | running | succeeded | failed
```

**FACT — APIs**:

```text
POST /api/v1/agents/{agent_id}/execute
GET  /api/v1/agents/{agent_id}/runs
GET  /api/v1/runs
GET  /api/v1/runs/{run_id}
```

Global list supports `agent_id`, `status`, `page_size` (1–100), cursor, stable
`created_at DESC, id DESC`. No date range and no aggregate query exist.

**FACT — error semantics:**

- `execution_interrupted_before_dispatch` is a `failed` Run error code.
- `execution_interrupted_outcome_unknown` is a `failed` Run error code.
- `provider_dispatched_at` exists in the DB but is not exposed in `ExecutionRunResponse`.

**FACT — assessment-time dev snapshot:** 189 Runs:

```text
queued=6, running=2, succeeded=98, failed=83
failed error codes:
  execution_interrupted_before_dispatch=53
  execution_interrupted_outcome_unknown=14
  other test/provider failures=16
```

**FACT — available derivations:** counts, rates, duration, provider/model grouping, and error-code
grouping are computable from fields, but only by reading Run pages or adding a server aggregate.

### 3.3 Events

**FACT:** Only Agent lifecycle events exist. There is no global event query, no event-type filter, no
time-range filter, and no Run-to-event relation. Events cannot be used as a unified Operations activity
timeline without a new API.

### 3.4 Approvals

**FACT — NOT_IMPLEMENTED:** No Approval table, model, route, service, schema, or API exists. The
Approvals page is a `PlannedModulePage` stating that no approval requests or queues exist.

**FACT:** Admin users have `MEMBER_MANAGE`, but no approval runtime uses it.

### 3.5 Audit

**FACT — NOT_IMPLEMENTED as compliance audit:** No AuditEvent table, audit query API, evidence chain,
retention, export, or approval linkage exists.

**FACT:** `AgentEvent` is an append-only Agent lifecycle record protected by `audit:read`. It is not a
general security audit log and does not contain Run ID, policy decision, approval, or execution result.

**FACT:** Normal application logs and request IDs are not compliance audit records.

### 3.6 Tenant / RLS

**FACT:** Agent, AgentEvent, and ExecutionRun repositories explicitly filter `tenant_id`; request UoW
sets transaction-local `eaos.user_id` / `eaos.tenant_id`; PostgreSQL RLS is enabled for these tables.

**FACT:** Current runtime API role is tenant-scoped. Any new summary API must use the same UoW and RLS;
no BYPASSRLS/admin connection may be used.

**FACT:** The Global Runs router and Console Runs/Execution UI are part of the current uncommitted E.3
worktree; E.4-0 did not change them.

## 4. Console Capability Inventory

| Page | Current state | Data source | Missing capability | E.4 reuse |
|---|---|---|---|---|
| Overview `/` | Dynamic Agent summary + readiness | `useAgentsQuery`, `useReadinessQuery` | Not full tenant; no Run metrics; no time range | High layout/StatCard/chart reuse |
| Agent Registry `/agents` | Real list/filter/pagination/create | Agent API | No operation metrics per Agent | High |
| Agent Detail `/agents/:id` | Real lifecycle, Runs, Events, Execute | Agent/Run/Event APIs | No cross-Agent ops summary; events need audit:read | High |
| Global Runs `/runs` | Real tenant list, Agent/status filter, cursor | `/runs` API | No time range; no server aggregates | High drill-down |
| Run Detail `/runs/:id` | Real direct detail | `/runs/{id}` | No execution event timeline | High |
| Tools & MCP `/tools` | Planned placeholder | None | NOT_IMPLEMENTED | Low |
| Policies `/policies` | Planned placeholder | None | NOT_IMPLEMENTED | Low |
| Approvals `/approvals` | Planned placeholder | None | NOT_IMPLEMENTED | None until backend |
| Audit `/audit` | Planned placeholder | None | NOT_IMPLEMENTED | None until backend |
| Settings `/settings` | Available UI settings | Local UI store | No operational metrics | Low |

**FACT — Overview limitation:** `OverviewPage` flattens `agentsQuery.data.pages`, but does not call
`fetchNextPage`. With a 50-item page and 93 current Agents, the displayed "Loaded records" and status
counts are page-set counts, not Tenant totals.

**FACT — reusable UI:** `StatCard`, `Card`, `DataTable`, `StatusBadge`, `PageHeader`, `Tabs`,
`EmptyState`, `ErrorState`, `LoadingState`, `Badge`, Recharts bar chart, Agent/Run status badges.

**FACT — missing shared pieces:** no time-range control, no run-level status distribution chart, no
tenant-wide activity timeline, no Approval/Audit data components.

**FACT — tenant keys:** Agent, Run, Run-detail, and event query keys include tenant ID. New E.4 data must
follow the same pattern.

## 5. Metrics Data Dictionary

Definitions below are proposed product definitions and must be fixed before E.4-1.

| Metric | Business meaning | Source | Calculation | Time range | Implementability |
|---|---|---|---|---|---|
| Total Agents | Tenant Agent count | Agent API `GET /agents` | count all pages by tenant | Current | AVAILABLE_WITH_LIMITATION (client page loop); NEEDS_BACKEND_SUPPORT for scalable KPI |
| Active Agents | Active count | Agent API status filter | `status=active`, count all pages | Current | AVAILABLE_WITH_LIMITATION |
| Draft/Disabled/Archived | State counts | Agent API status filter | count per status, all pages | Current | AVAILABLE_WITH_LIMITATION |
| Total Runs | Tenant Run count | `/runs` API | count all pages | 7/30 days | AVAILABLE_WITH_LIMITATION; no date filter |
| Queued/Running | In-flight count | `/runs?status=...` | count all pages | Current | AVAILABLE_WITH_LIMITATION |
| Succeeded Runs | Terminal successes | `/runs?status=succeeded` | count all pages | 7/30 days | AVAILABLE_WITH_LIMITATION |
| Failed Runs | All failed Runs | `/runs?status=failed` | count all pages | 7/30 days | AVAILABLE_WITH_LIMITATION |
| Unknown Outcome | Failed with unknown error code | `/runs?status=failed` | exact `error.code=execution_interrupted_outcome_unknown` | Current / 7/30 | AVAILABLE_WITH_LIMITATION |
| Before Dispatch Interrupted | Failed before provider dispatch | `/runs?status=failed` | exact `error.code=execution_interrupted_before_dispatch` | Current / 7/30 | AVAILABLE_WITH_LIMITATION |
| Success Rate | Terminal success proportion | Run data | `succeeded / (succeeded + failed)`; queued/running excluded; unknown remains in failed denominator and is shown separately | 7/30 days | AVAILABLE_WITH_LIMITATION; NEEDS_BACKEND_SUPPORT for authoritative KPI |
| Failure Rate | Terminal failure proportion | Run data | `failed / (succeeded + failed)`; disclose that unknown is included in failed | 7/30 days | AVAILABLE_WITH_LIMITATION |
| Average Duration | Mean terminal duration | Run data | mean(`completed_at - started_at`) for terminal Runs; disclose nulls | 7/30 days | AVAILABLE_WITH_LIMITATION |
| P50/P95 Duration | Latency percentile | Run data | `percentile_cont` over completed terminal Runs with valid timestamps/latency; disclose sample | 7/30 days | NEEDS_BACKEND_SUPPORT for accurate aggregate |
| Run Trend | Run volume/outcome by bucket | Run data | Group by day/hour, status/error code | 7/30 days | NEEDS_BACKEND_SUPPORT for bounded server query |
| Runs by Agent | Agent-level execution stats | Run data + Agent IDs | group by `agent_id`; join Agent names client-side/API | 7/30 days | AVAILABLE_WITH_LIMITATION |
| Runs by Provider/Model | Provider mix | Run data | group by `provider`, `model` | 7/30 days | AVAILABLE_WITH_LIMITATION |
| Pending Approvals | Awaiting decision | Approval API | NOT_IMPLEMENTED | Current | NOT_IMPLEMENTED |
| Audit Events | Compliance evidence | Audit API | NOT_IMPLEMENTED | Current | NOT_IMPLEMENTED |
| Activity Timeline | Unified operations activity | Agent events + Run + approvals/audit | no unified source | 7/30 days | NOT_IMPLEMENTED / NEEDS_BACKEND_SUPPORT |

### Metric rules

- Never compute Tenant totals from only the first page.
- Never mix `queued`/`running` into success/failure denominator.
- Unknown Outcome is a subset of `failed` status by DB semantics, but must not be presented as an
  ordinary failure. Show it separately and disclose that the primary success-rate denominator includes
  all failed Runs.
- Before-dispatch interruption is a subset of failed and must be shown separately.
- P95 requires a declared sample and algorithm; no fake value when samples are insufficient.
- Time range is mandatory for historical KPIs. Current APIs have no date filter.
- No approvals/audit numbers unless real APIs exist.

## 6. E.4-1 Product Design

### 6.1 Header

- Tenant context (existing topbar).
- Time range: 7 days / 30 days (future server-filtered).
- Last refreshed timestamp.
- Manual refresh.
- If backend summary unavailable, show a clear "Metrics unavailable" state, not zero.

### 6.2 KPI row

Only display metrics backed by the chosen implementation:

1. Total Agents.
2. Active Agents.
3. Total Runs (7/30d).
4. Success Rate (terminal denominator).
5. Failed Runs (includes unknown and before-dispatch; separate sub-counts).
6. Unknown Outcome (prominent warning, separate).
7. Before-Dispatch Interrupted (warning).

No Pending Approvals, Audit Events, or fabricated values.

### 6.3 Execution trend

- Run volume by day.
- Succeeded / failed count by day.
- Unknown outcome count by day.
- P95 latency by day only if sample and server aggregation exist.

Do not draw a chart from a partial page.

### 6.4 Attention queue

Priority:

1. Unknown Outcome — exact error code; require investigation before re-execution.
2. Long-running — `status=running` and `started_at` beyond a declared threshold (e.g. 15 min);
   threshold not currently defined; no server filter.
3. Failed Runs — all failed; distinguish ordinary failure vs interrupted.
4. Before-dispatch interruption.
5. Disabled/archived Agent Run activity — requires Agent+Run join; no current aggregate API.

Each item links to `/runs/{run_id}` or `/agents/{agent_id}`.

### 6.5 Recent activity

- Real option now: recent Global Runs (created_at) and Agent Detail lifecycle events.
- Not available: unified Agent lifecycle + Run + approval + audit timeline.
- If shown, label sources separately; never label AgentEvent as compliance audit.

### 6.6 Quick links

Only valid routes:

```text
/agents
/runs
/runs/:runId
```

Do not link Approvals/Audit as operational pages until implemented.

## 7. API Gaps

| Gap | Evidence | E.4 impact |
|---|---|---|
| No tenant aggregate endpoint | Agent/Run APIs are paginated lists | KPI correctness/scalability |
| No date-range filters | Agent and Run routers only filter status/agent/cursor | 7/30-day metrics impossible server-side |
| No success/failure/latency aggregate | Run schema exposes raw Runs only | KPI/P95/trend need client loops or backend |
| No unknown/before-dispatch filter | Only `status=failed` filter | attention query must inspect all failed pages |
| No global Agent events endpoint | `/agents/{id}/events` only | no unified activity timeline |
| No Run-event/audit relation | AgentEvent has no Run ID | cannot prove execution audit trail |
| Approval model/API absent | no table/route/schema | Pending Approvals NOT_IMPLEMENTED |
| Audit model/API absent | no table/route/schema | Audit KPI NOT_IMPLEMENTED |
| `provider_dispatched_at` not exposed | schema omits it | cannot show dispatch state directly; error code is current proxy |
| No P95 helper | only per-run `latency_ms` | percentile must be server-computed |

## 8. Implementation Options

### Option A — Frontend only

Load all Agent pages and all Run pages; aggregate in the browser; filter time client-side.

- Pros: no backend change; fastest demo.
- Cons: unbounded queries; no date filter; page loops; inconsistent snapshots; poor performance at scale;
  violates the spirit of a trustworthy tenant-wide KPI.
- Suitable only for a small dataset demo, not enterprise operations.

### Option B — Minimal backend summary API

Add one tenant-scoped endpoint such as:

```text
GET /api/v1/operations/summary?window=7d|30d
```

Return:

- Agent counts by status;
- Run counts by status;
- unknown/before-dispatch counts;
- success/failure rates with explicit denominator;
- average/P50/P95 duration with sample count;
- time series buckets;
- optional provider/model and Agent groupings.

Use existing tables/indexes; no migration required. Use the existing UoW/RLS and `agent:read`. For
attention lists, reuse `/runs` filters or add a small query only if required.

- Pros: accurate, bounded, one round trip, server-side time range, scalable.
- Cons: backend work/tests; requires percentile semantics.

### Option C — Staged

1. Add the summary API (Option B) for KPIs/trend.
2. Build Console KPI + attention against summary + existing Runs.
3. Add activity/approval/audit only after their domain APIs exist.

- Pros: investor-demo KPI trustworthy; incremental.
- Cons: two-layer work; still no approvals/audit.

### Recommendation

**Recommended: Option C, with Option B as its first backend step.**

The current tenant has 93 Agents and 189 Runs, so a frontend-only demo would appear to work today, but
would be structurally wrong for E.4 and would encourage unbounded page loops. A single summary endpoint
is small, requires no schema migration, and makes every displayed KPI traceable to a server calculation
under RLS.

If CTO insists on a no-backend demo for a fixed small dataset, Option A may be used only with an explicit
"sample/partial data" label and no claim of tenant-wide completeness.

## 9. E.4-1 Implementation Tasks

### Backend

1. Add `GET /api/v1/operations/summary` with `window=7d|30d` and `agent:read`.
2. Define response schema with explicit `denominator`, `sample_size`, `generated_at`, and unavailable
   fields rather than fabricated values.
3. Add tenant-scoped aggregate repository (Agents by status; Runs by status/error code; duration samples;
   trend buckets; optional provider/model/Agent grouping).
4. Preserve RLS/UoW; no admin connection.
5. Test counts/rates/unknown/before-dispatch/date boundaries under real PostgreSQL, plus RBAC/tenant 403/404.
6. Do not add approval/audit fields.
7. No migration initially; assess indexes only if EXPLAIN shows need.

### Console

1. Replace the Overview's agent-only summary with an Operations Overview using the summary API.
2. Add time-range selector (7/30 days) and refresh timestamp.
3. KPI cards only for supported data.
4. Add trend chart with real buckets.
5. Add attention section for unknown/before-dispatch/failed/long-running where data supports it.
6. Add links to `/runs`, `/agents`, Run detail.
7. Keep Approvals/Audit as not implemented; do not show fake counts.
8. Add tenant-aware query keys, loading/error/empty states, and tests.
9. Reuse `StatCard`, `Card`, `DataTable`, `StatusBadge`, `ErrorState`, `LoadingState`, Recharts.

### Later, not E.4-1

- Approval model/API/queue.
- Audit event model/chain/export.
- Global Agent event timeline.
- Unified activity timeline and Run-event linkage.

## 10. E.4-1 Acceptance Criteria

- Every displayed KPI has a named API endpoint, field, formula, time range, and denominator.
- Tenant totals are not computed from a single page.
- No Pending Approvals/Audit values are shown without real APIs.
- Unknown Outcome is displayed separately and never counted as ordinary failure in the UI.
- Success/failure rates exclude queued/running and disclose unknown handling.
- P95 shows sample size and is hidden/annotated when insufficient.
- Time range and tenant switching reset data, cursor, and cache keys.
- All new queries use the existing TenantContext + RLS.
- 403/404/empty/error states are explicit.
- No new infrastructure or migration in E.4-1 unless separately approved.
- Tests cover aggregate correctness, tenant isolation, RBAC, unknown semantics, and UI states.

## 11. Risks and Unknowns

- **HIGH:** frontend-only aggregation becomes slow/inaccurate as Runs grow.
- **HIGH:** no Approval/Audit backend; those cards must remain unavailable.
- **MEDIUM:** no time-range API; server summary must define boundaries/timezone.
- **MEDIUM:** P95 sample semantics undefined; do not show a number without sample count.
- **MEDIUM:** AgentEvent requires `audit:read`; operators may not see activity.
- **MEDIUM:** no Run-event/audit linkage; cannot claim a complete execution audit trail.
- **MEDIUM:** no explicit "long-running" threshold product decision.
- **UNKNOWN:** data retention, SLA, expected volume, timezone/business calendar.
- **UNKNOWN:** whether provider/model latency includes recovery/unknown runs.

## 12. Verification and Workspace Status

This assessment performed read-only inspection and read-only PostgreSQL `SELECT` counts. No source,
database rows, schema, config, credentials, or migration were changed. No tests were required for this
assessment; E.4-1 must add the tests listed above.

OpenSpec planning change:

```text
openspec/changes/phase-e-4-0-operations-workbench-assessment/
```

No existing OpenSpec Change was modified.

## 13. Final Status

```text
SOURCE_MODIFICATION = NO
DATABASE_MODIFICATION = NO
MIGRATION = NO
CONFIG_MODIFICATION = NO

GIT_ADD = NO
GIT_COMMIT = NO
GIT_PUSH = NO
UNTRACKED_CLEANUP = NO
```
