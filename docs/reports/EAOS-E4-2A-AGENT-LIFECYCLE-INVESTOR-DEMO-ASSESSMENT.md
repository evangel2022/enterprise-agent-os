# EAOS E.4-2A — Agent Lifecycle Investor Demo Assessment

**Mode:** read-only assessment  
**Repository:** enterprise-agent-os

## 1. Executive Decision

**FUNCTIONAL:** Agent lifecycle is implemented end-to-end. Registry create, Draft display, Activate,
Disable, Archive, Restore, revision changes, lifecycle event records, and tenant isolation are real.

**INVESTOR DEMO READY:** **CONDITIONAL — NO until stale presentation copy is corrected.** The Agent
Detail and Registry still state that creation, lifecycle transitions, execution, and runtime are
“not implemented / deferred / read-only.” Those statements directly contradict working controls and
would undermine an investor walkthrough.

No source was modified in this assessment. The issues below are findings and minimal recommendations
for the next implementation phase.

## 2. Git Baseline

**FACT**

```text
Branch:      master
HEAD:        78bb3de3f3858afd5a15fe1f5a2ebb9af9174328
Staged:      0
Modified:    18
Untracked:   158
```

All E.3/E.4 worktree changes were preserved. No reset, clean, stash, checkout, rebase, commit, push,
or file deletion was performed.

## 3. Agent Registry — Current State

### 3.1 Real API

**FACT**

```http
GET /api/v1/agents?page_size=50&cursor=...
GET /api/v1/agents/{agent_id}
POST /api/v1/agents
```

The list API supports server-side `status`, `risk_level`, `agent_type`, cursor, and `page_size` up to
100. It returns full Agent records with `next_cursor` / `has_more`.

Assessment-time tenant snapshot:

```text
total agents = 105
draft=35, active=45, disabled=13, archived=12
agent events = 200
```

### 3.2 UI behavior

**Supported:**

- Agent table with name, description, type, state, risk, revision, updated time.
- Link from every row to Agent Detail.
- `New agent` creation entry.
- Status and risk filters.
- Search across name, slug, description, and type of **loaded** records.
- `Load more` cursor pagination.
- Loading, API error, empty tenant, no-filter-match, and cursor-anomaly states.
- Tenant query keys include tenant ID.

**Limitations:**

- Status/risk filters are client-side over already loaded pages only. The API supports server-side
  filters, but the UI does not send them. On a 105-Agent tenant with a 50-item first page, a filter can
  miss matching Agents on later pages until the operator loads more.
- Agent type is displayed but has no filter control.
- Header/footer copy says creation and execution are out of scope, which is false.
- The table is labeled “Read-only agent inventory” although lifecycle writes and execution exist.

## 4. Agent Detail — Current State

### 4.1 Real API evidence

**FACT — all four states were read from the live API:**

| State | Revision | Detail/event evidence |
|---|---:|---|
| Draft | 1 | Created event only; Execute disabled |
| Active | 2 | `created`, `activated`; Execute available |
| Disabled | 3 | `created`, `activated`, `disabled`; reason present in the existing sample |
| Archived | 3 | `created`, `activated`, `archived`; `archived_at` set; Restore available |

Representative event fields:

```text
action=activated
from_status=draft
to_status=active
actor_user_id=<UUID>
reason=null on the UI-created E2E Agent
occurred_at=<timestamp>
revision=2
request_id=<request UUID>
```

All four states are rendered with the correct status badge and lifecycle controls.

### 4.2 Lifecycle controls

**FACT**

- Draft: Edit, Activate, Disable, Archive, Copy record ID; Execute disabled.
- Active: Edit, Disable, Archive, Execute.
- Disabled: Edit, Activate, Archive; Execute disabled.
- Archived: Restore only; Edit/Execute hidden.
- Archive/Restore require a reason through `AgentReasonForm`.
- Activate/Disable are immediate and do **not** request a reason.
- Revision is displayed in the header and after transitions.
- Lifecycle mutation updates the Agent cache and invalidates Agent events, so the Events tab refreshes
  after Activate/Disable.
- The backend uses `If-Match` with the current revision and returns 412 on concurrent changes; the UI
  has a conflict message and Refresh action.

### 4.3 Details shown

Shown:

```text
name, description, slug, type, status, risk, revision,
created_at, updated_at, archived_at,
configuration JSON, runtime provider/model/temperature/max tokens/thinking/system prompt
```

**Not shown despite API support:**

```text
created_by
updated_by
archived_by
```

The API returns these UUIDs. The detail page does not display them. Events show `actor_user_id` as a
raw UUID and a request ID, but no human-readable user name.

### 4.4 Permission and tenant behavior

**FACT — live API checks:**

```text
foreign tenant Agent ID -> HTTP 404 agent_not_found
unprovisioned/non-member token -> HTTP 403 user_not_provisioned
```

The API and repositories are tenant-scoped. Detail errors render a 404 “not available in current
tenant” state; event errors render a specific `audit:read` 403 explanation.

**FACT — permission-matrix limitation:** the UI chooses Activate/Disable/Archive/Restore/Edit/Execute
from Agent status only, not from the current role. A viewer/auditor can see controls they cannot use
and will receive a backend 403. Backend authorization remains correct; this is a presentation/UX issue.

### 4.5 Stale and contradictory copy — primary demo blocker

**FACT — current UI text contradicts implemented functionality:**

1. Agents page description: “registration and execution remain out of scope.”
2. Agents page footer: “Creation, lifecycle changes, execution … are not available.”
3. Agent table ARIA label: “Read-only agent inventory.”
4. Detail notice: “This Agent is read-only in the current Console. Creation, lifecycle transitions,
   and execution are not implemented.”
5. Availability card: “Runtime execution — Deferred.”
6. Record identity: “Read-only in Console.”
7. Events copy calls Agent events “audit events,” while Governance/Availability says “Audit evidence
   — Deferred.”
8. Registry creation and execution are visibly available, making the copy immediately falsifiable.

This is the most important issue for an investor walkthrough. It is presentation-only; no lifecycle
function is missing.

## 5. Agent Lifecycle Demo Flow

### Proposed flow — all steps supported

1. Open `/agents`.
2. Click **New agent**.
3. Enter a descriptive demo name, slug, and **purpose/description**; choose type and risk.
4. Create; land on Agent Detail with the “created successfully” notice.
5. Confirm Draft, revision 1, description, risk, and configuration.
6. Open **Events**; show the `created` event with actor, timestamp, revision.
7. Return to Overview and click **Activate**.
8. Confirm Active, revision 2, and success notice.
9. Open Events; show `activated` from draft → active, timestamp, revision, actor.
10. Click **Disable**.
11. Confirm Disabled, revision 3, and success notice.
12. Open Events; show `disabled` from active → disabled.

Optional Archive/Restore flow is supported and requires a reason. It is not necessary for the core
lifecycle demo.

### Caveats

- Use an **owner** account: Operator lacks activate/disable/archive/restore and `audit:read`; Viewer
  lacks all lifecycle writes and events.
- Describe the Agent’s purpose; several existing E2E Agents have empty descriptions and look like test
  fixtures rather than a product.
- Activate/Disable events have no human rationale because those controls do not collect a reason.
- The initial created event and UI-created Activate event can both have coarser same-second timestamps
  in this environment; the revision and action distinguish them.

## 6. Investor UX Assessment

| Question | Assessment |
|---|---|
| Can an investor understand the Agent’s identity and purpose? | Yes, if the demo Agent has a meaningful name/description; current test Agents often do not. |
| Can the lifecycle state be understood? | Yes — badges and explicit controls are clear. |
| Can the reason for the current state be understood? | Partially. Events show transitions, but Activate/Disable do not capture reasons; actor is a UUID. |
| Is lifecycle change evidence visible? | Yes — Events tab has action, from/to, timestamp, revision, actor ID, request ID. |
| Missing/confusing information? | Created/updated by not shown; actor UUIDs; stale read-only/deferred copy; “audit event” terminology; client-only filters. |
| Does Detail have independent value? | Yes — identity, configuration, runs, events, and governance availability. |

### Minimal necessary improvements

**P0 — Demo credibility**

- Remove/replace all read-only/not-implemented/deferred statements for creation, lifecycle, execution,
  and runtime on Agents and Agent Detail.
- Align Availability with reality: Inventory read, Runtime execution, and lifecycle are available;
  Approvals/Policy binding/Compliance audit remain deferred.

**P1 — Evidence clarity**

- Show Created by / Updated by (at minimum the UUIDs already returned; preferably display names if a
  user directory is added later).
- Add a human-readable actor label next to `actor_user_id`.
- Label Agent Events as **lifecycle evidence**, not compliance audit evidence.
- Role-gate or disable lifecycle actions with an explanation for roles lacking permission.

**P2 — Demo ergonomics**

- Fill demo Agent descriptions; avoid E2E-named records.
- Optionally collect a reason for Activate/Disable so the timeline answers “why.”
- Prefer server-side Registry status/risk filtering; at minimum label filters as applying to loaded pages.

## 7. Verdict

```text
AGENT_LIFECYCLE_FUNCTIONAL = YES
REGISTRY_DEMO_VALUE = YES with copy/filter caveats
DETAIL_DEMO_VALUE = YES
LIFECYCLE_EVENT_EVIDENCE = YES
TENANT_ISOLATION = YES
PERMISSION_ENFORCEMENT = YES (backend)
INVESTOR_DEMO_READY = CONDITIONAL — fix P0 copy before the live walkthrough
```

Current code can execute the entire lifecycle demo. It should not be presented as a finished lifecycle
product until the stale read-only/deferred copy is corrected and the created/updated actor evidence is
made legible.

## 8. Scope and Workspace Safety

- No Agent was created, activated, disabled, archived, or restored during this assessment.
- Only live GET requests and read-only PostgreSQL SELECTs were used.
- No source file, database schema, migration, RBAC/RLS, Recovery Worker, config, or credential was
  modified.
- This report is the only new repository artifact.
