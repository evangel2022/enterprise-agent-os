# EAOS Capability Boundaries

**Status as of E.4-2D rehearsal.**

## Available

| Capability | Evidence |
|---|---|
| Agent Registry | Tenant-scoped API, pagination, Search, State/Risk/Type filters |
| Agent Registration | UI New Agent, API create, Draft/Revision 1 |
| Agent Lifecycle | Activate, Disable, Archive, Restore; revision and If-Match |
| Lifecycle Evidence | Append-only AgentEvent timeline with actor, action, from/to, time, revision, request ID |
| Runtime Execution | Active Agent execution, Idempotency-Key, persisted ExecutionRun |
| Deterministic Runtime | Server default when Agent has no runtime configuration; `deterministic-echo` |
| Global Runs | Tenant-scoped list, Agent/Status filter, cursor pagination, Run detail |
| Unknown Outcome Handling | Distinguishes `execution_interrupted_outcome_unknown`, no automatic retry, explicit confirmation |
| Before-dispatch Handling | Distinguishes `execution_interrupted_before_dispatch` from Unknown Outcome |
| Operations Overview | Tenant-wide KPIs, server trend, attention counts, recent Runs |
| Role-aware Console | Owner/Admin/Operator/Auditor/Viewer action visibility; backend 403 remains authoritative |

## Partially Available

| Area | Limitation |
|---|---|
| Actor identity | UUID only; no user directory/display name |
| Activate/Disable rationale | No reason field; Lifecycle Evidence `reason` is null |
| Registry Search | Client-side over loaded server-filtered pages |
| Rolling trend | 7×24h may span 8 UTC date buckets; 30×24h may span 31 |
| Risk drill-down | Attention is count-only; no exact Unknown Outcome filter on Runs |
| Runtime display | Fixed demo Agent has no explicit runtime config; deterministic provider is server default |

## Deferred / Not Implemented

| Capability | Status |
|---|---|
| Approval workflow | Deferred |
| Compliance Audit | Deferred; lifecycle events are not full compliance audit |
| Advanced Policy Binding | Deferred |
| P50/P95 latency analytics | Deferred |
| Provider/model analytics | Deferred |
| Agent historical ranking | Deferred |
| Unified activity timeline | Deferred |
| Long-running policy | Deferred |
| External user directory | Not implemented |

## Important semantic boundaries

- `Platform Healthy` means infrastructure/dependency readiness only.
- `Unknown Outcome` is a subset of Failed and is never counted as ordinary failure in the UI.
- `Before Dispatch Interrupted` is also a subset of Failed.
- Success Rate uses terminal Runs only: `succeeded / (succeeded + failed)`.
- Agent lifecycle evidence is append-only but not a compliance audit log.
- The deterministic runtime is not an LLM and must not be described as one.
