# EAOS E.4-2C — End-to-End Investor Demo Rehearsal

**Date:** 2026-11-10 (Asia/Shanghai)  
**Mode:** real browser + real Keycloak session + real Tenant API + deterministic runtime

## 1. Git State

### Before rehearsal

```text
Branch:      master
HEAD:        78bb3de3f3858afd5a15fe1f5a2ebb9af9174328
Staged:      0
Modified:    23
Untracked:   162
```

### After rehearsal / P0 polish

```text
Branch:      master
HEAD:        78bb3de3f3858afd5a15fe1f5a2ebb9af9174328
Staged:      0
Modified:    24
Untracked:   163
```

All E.3/E.4 worktree changes were preserved. No Git mutation, deletion, or cleanup was performed.

## 2. Environment Check

| Check | Result |
|---|---|
| Console | PASS — Vite Console served at `http://127.0.0.1:4173` |
| Keycloak | PASS — real test-owner Direct Grant session injected into OIDC storage |
| Owner role | PASS — `Local Agent Registry Tenant`, `role=owner` |
| Tenant context | PASS — one active membership |
| Readiness | PASS — PostgreSQL, Redis, OPA all `up`, status `ready` |
| Operations Summary API | PASS — `GET /operations/summary?window=7d` HTTP 200 |
| Agent API | PASS — live registry/detail/lifecycle/events |
| Lifecycle Events API | PASS — `audit:read` owner access |
| Provider | PASS — deterministic Provider, model `deterministic-echo` |
| Real execution | PASS — actual API execution completed successfully |
| Paid external LLM | NOT USED |

No credentials or tokens are included in this report.

## 3. Demo Flow A — Operations Overview

**PASS**

Real Overview values at rehearsal start:

```text
Total Agents:   111
Active Agents:  49
Total Runs:     205
Success Rate:   54.1% (105 succeeded / 89 failed = 194 terminal Runs)
Failed Runs:    89
Unknown Outcome:16
Queued:          7
Running:         4
Before dispatch:55
Trend buckets:   8 UTC calendar dates
Trend total:     205 (reconciles with Total Runs)
```

Observed:

- `Platform Healthy` is infrastructure readiness only.
- Success Rate explanation showed `Succeeded / (Succeeded + Failed)`.
- Unknown Outcome was visibly separate from ordinary Failed Runs.
- Trend rendered server-computed daily buckets.
- Global Runs navigation worked.
- No P95 or fabricated latency was shown.

## 4. Demo Flow B — Agent Lifecycle

**PASS**

One demo Agent was created through the UI. No existing Agent was modified.

```text
Name: Supplier Risk Review Agent
Type: Workflow
Risk: Medium
Agent ID: 72ac78af-73a7-4d19-8b5c-ba28f46b14b5
Slug: supplier-risk-review-e4-2c-1794242761335
```

Lifecycle sequence observed:

| Step | Status | Revision | Evidence |
|---|---|---:|---|
| Create | Draft | 1 | `created`: null → draft |
| Activate | Active | 2 | `activated`: draft → active |
| Disable | Disabled | 3 | `disabled`: active → disabled |
| Reactivate | Active | 4 | `activated`: disabled → active |

Created By and Updated By were displayed as user IDs. Lifecycle Evidence showed action, state transition,
timestamp, revision, actor user ID, request ID, and reason (null for activate/disable).

No lifecycle reason was entered for Activate/Disable. The Agent remained Active at the end of the
rehearsal.

## 5. Demo Flow C — Runtime Execution

**PASS**

The demo Agent was Active at revision 4 when executed through Agent Detail.

```text
Run ID:         ffef1e37-1f75-4687-808b-61b8ab945548
Status:         succeeded
Provider:       deterministic
Model:          deterministic-echo
Agent revision: 4
Created:        2026-11-09T16:46:05.012317Z
Completed:      2026-11-09T16:46:05.041053Z
API latency_ms: 0
UI duration:    16 ms
Error:          null
```

Actual output summary:

```text
result:  Execution completed successfully
runtime: deterministic-echo
message: Review supplier risk signals and produce a structured procurement recommendation.
```

Agent Detail and Run detail returned the same Run ID, status, provider/model, revision and timestamps.
This was a real API execution, not a mocked success. It uses the deterministic Provider; no paid external
LLM was called.

## 6. Demo Flow D — Global Runs

**PASS**

- Opened Global Runs.
- Filtered by `Supplier Risk Review Agent`.
- Table showed exactly one Run on the page.
- Run ID `ffef1e37…` was linked to the Run detail.
- Run detail showed Succeeded, revision 4, provider/model, duration, input/output, request ID and trace ID.
- Agent Detail and Global Runs agreed.

## 7. Demo Flow E — Execution Risk Handling

### Unknown Outcome — PASS

An existing active Agent with Unknown Outcome history was opened. A fresh Execute attempt opened:

```text
Previous execution outcome is unknown
```

The dialog explained:

- The prior Run may have reached the external system;
- EAOS could not confirm the outcome;
- This action does not automatically retry;
- The operator must explicitly choose “Execute anyway”.

The dialog was canceled. No execution request was sent. Confirmed by PostgreSQL:
`unknown_agent_runs_after_16 = 0`.

Existing Unknown Outcome Run detail also displayed “执行结果未知” with the exact error code
`execution_interrupted_outcome_unknown`.

### Before Dispatch — PASS

Existing Run `82202221-bd87-4795-9ac0-6b7702771a71` displayed:

```text
Interrupted before dispatch
```

and explained that no Provider dispatch occurred and the operator may explicitly start a new execution.

### Risk interaction semantics

- No automatic retry observed.
- No automatic new Run created by opening/canceling the risk dialog.
- Unknown Outcome is clearly distinct from before-dispatch interruption.
- Existing Global Runs and Run detail are readable.

## 8. Screenshots

Standard path:

`apps/console/e2e/test-results/e2e-screenshots/`

| Screenshot | Path |
|---|---|
| Overview | `rehearsal-final-overview.png` |
| Agent Detail / Active | `rehearsal-final-agent-detail.png` |
| Lifecycle Evidence | `rehearsal-final-lifecycle-evidence.png` |
| Global Runs filtered | `rehearsal-final-global-runs.png` |
| Successful Run detail | `rehearsal-final-run-detail.png` |
| Unknown Outcome dialog | `rehearsal-final-unknown-outcome.png` |
| Unknown Outcome Run detail | `rehearsal-final-unknown-run-detail.png` |
| Before-dispatch Run detail | `rehearsal-final-before-dispatch.png` |

## 9. Demo Data and IDs

Created during rehearsal:

```text
Agent ID:   72ac78af-73a7-4d19-8b5c-ba28f46b14b5
Agent name: Supplier Risk Review Agent
Final state: active
Revision:   4
Created by: 89a20b9e-df1a-484a-9ad8-65aa8ca76f66
Run ID:     ffef1e37-1f75-4687-808b-61b8ab945548
Run status: succeeded
```

Lifecycle Events:

```text
created    rev 1  null → draft
activated  rev 2  draft → active
disabled   rev 3  active → disabled
activated  rev 4  disabled → active
```

No existing Agent was edited, archived, restored, or deleted. No additional demo Agent was created.

## 10. P0 Findings and Fixes During Rehearsal

The following genuine demo blockers were found and fixed with minimal UI changes:

1. Global footer still said `Read-only control surface` → now `Lifecycle-enabled control surface`.
2. Runs page meta said `Read-only · Live API` → now `Live API · Execution history`.
3. Run detail breadcrumb displayed `Console / Console` → now `Console / Run detail`.
4. Creation/activation/execution success banners could stack during a lifecycle/execution sequence →
   creation notice is dismissed on the next action; lifecycle notice is cleared when execution starts or
   completes.

No backend, database schema, RBAC/RLS, Provider, Recovery Worker, Idempotency, or credential changes
were made.

## 11. Remaining Limitations

- Actor, Created By, and Updated By are UUIDs; there is no user directory to resolve display names.
- Activate/Disable do not collect a reason; Lifecycle Evidence shows `reason=null` for those events.
- Unknown Outcome risk demo uses an existing test/seed Agent with a technical name. The dialog and Run
  detail are clear, but the underlying Agent name is not investor-polished.
- The demo Agent has no explicit runtime block in config; the server used its deterministic default.
- The 7-day rolling window produced 8 UTC calendar-date buckets because it spans partial boundary days;
  trend totals reconciled with Total Runs.
- Existing test/seed records remain in the tenant; Global Runs was filtered for the demo.
- No Approval or Compliance Audit capability is implied.

## 12. Verification

```text
Vitest:          109 passed / 21 files
Playwright:      11 passed
TypeScript:      PASS
ESLint:          PASS
Production Build:PASS
OpenSpec:        phase-e-4-2b-agent-lifecycle-console-polish strict validation PASS
```

## 13. Final Flags

```text
OVERVIEW_DEMO             = PASS
AGENT_LIFECYCLE_DEMO      = PASS
RUNTIME_EXECUTION_DEMO    = PASS
GLOBAL_RUNS_DEMO          = PASS
UNKNOWN_OUTCOME_DEMO      = PASS
INVESTOR_DEMO_READY       = YES
```

**Demo precondition:** use the Owner account, filter Global Runs to the demo Agent, and explain that
the runtime is deterministic (no paid external model).

## 14. Next-Stage Suggestions

1. Add a minimal user-directory projection for actor display names (not required for this demo).
2. Capture optional Activate/Disable reasons so every lifecycle event answers “why”.
3. Create a dedicated clean demo tenant or curated seed set before the live investor session.
4. Add an explicit runtime configuration to the demo Agent so its provider is visible in Detail.
5. Add a single Playwright lifecycle rehearsal test to prevent stale-copy and banner regressions.
6. Consider an exact Unknown Outcome filter or attention drill-down in a later phase.

## 15. Workspace Safety

```text
GIT_ADD = NO
GIT_COMMIT = NO
GIT_PUSH = NO
GIT_RESET = NO
GIT_CLEAN = NO
GIT_STASH = NO

DATABASE_SCHEMA_MODIFICATION = NO
MIGRATION = NO
RBAC_RLS_MEMBERSHIP_MODIFICATION = NO
PROVIDER_PROTOCOL_MODIFICATION = NO
RECOVERY_WORKER_MODIFICATION = NO
IDEMPOTENCY_MODIFICATION = NO
CREDENTIAL_MODIFICATION = NO

PAID_EXTERNAL_LLM_CALLS = 0
EXISTING_E3_E4_WORK_PRESERVED = YES
```
