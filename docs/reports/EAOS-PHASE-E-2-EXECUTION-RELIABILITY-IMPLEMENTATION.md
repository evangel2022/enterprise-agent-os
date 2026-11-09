# EAOS Phase E.2 — Execution Reliability Implementation

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `1606e26d2f345093544fc162a9838a97ed71d37a`
- **Implementation mode:** source, tests, migration and necessary config
- **Commit:** NOT EXECUTED
- **Push:** NOT EXECUTED
- **No history rewrite:** YES

Labels: **FACT**, **INFERENCE**, **UNKNOWN**.

## Final Status

```text
E2_IMPLEMENTATION = PASS
MIGRATION = PASS
IDEMPOTENCY = PASS
RECOVERY = PASS
POSTGRES_INTEGRATION = PASS
REGRESSION = PASS
GIT_COMMIT = NO
GIT_PUSH = NO
```

There is one material security exception and one residual rollback limitation, detailed below; CTO
acceptance is required for those before production rollout.

## 1. Actual Files Modified

Modified:

```text
.env.example
backend/app/api/routes/execution.py
backend/app/core/config.py
backend/app/domain/models.py
backend/app/main.py
backend/app/services/execution_service.py
backend/tests/test_agent_api.py
scripts/lib/api-environment.ps1
```

New:

```text
backend/app/services/execution_recovery.py
backend/migrations/versions/20261108_0012_execution_reliability.py
backend/tests/test_execution_reliability.py
```

The E.1 assessment report and other previously untracked files were preserved. No unrelated source
was modified.

## 2. Migration

**FACT:** actual chain:

```text
0011_deepseek_runtime_metadata
  -> 0012_execution_reliability
```

Applied result:

```text
0012_execution_reliability (head)
```

Added columns:

```text
provider_dispatched_at  TIMESTAMPTZ NULL
idempotency_key         VARCHAR(128) NULL
```

Added database objects:

```text
UNIQUE (tenant_id, actor_user_id, idempotency_key)
  WHERE idempotency_key IS NOT NULL

ix_execution_runs_status_created
ix_execution_runs_status_started

execution_runs_status_transition trigger
recover_stale_execution_runs(queued_before, running_before)
```

**FACT:** verified in PostgreSQL:

```text
3 indexes
1 status-transition trigger
1 recovery function
eaos_app has EXECUTE on the recovery function
eaos_app has SELECT on new columns and UPDATE on provider_dispatched_at
```

Migration was applied to the dev database only. No migration downgrade was executed.

## 3. Idempotency

**FACT:** execution API accepts optional:

```text
Idempotency-Key: <max 128 chars>
```

Implementation:

```text
backend/app/api/routes/execution.py:72-96
backend/app/services/execution_service.py:72-188,318-341
backend/app/domain/models.py:514-540
```

Rules implemented:

- same tenant + actor + key + agent + input: return existing Run, no Provider call;
- same key with different agent/input: `IdempotencyConflictError` → HTTP 409;
- different key: new Run;
- no key: legacy behavior;
- database partial unique index is the final concurrency guard;
- on `IntegrityError`, the losing writer re-reads the winning Run and validates agent/input.

No Python-only lock is used as the final guard.

## 4. Dispatch Marker

**FACT:** before `runtime.execute()`:

```text
backend/app/services/execution_service.py:212-226,341
```

The store performs a conditional UPDATE:

```text
WHERE id = run_id
  AND status = 'running'
  AND provider_dispatched_at IS NULL
```

If exactly one row is not updated:

```text
DispatchRejectedError
```

is raised and the Provider is not called.

The marker semantics are conservative: a crash after marker commit but before HTTP dispatch is treated
as outcome unknown.

## 5. Recovery

**FACT:** new service:

```text
backend/app/services/execution_recovery.py
```

Rules:

```text
stale queued
  -> failed, execution_interrupted_before_dispatch

stale running + provider_dispatched_at IS NULL
  -> failed, execution_interrupted_before_dispatch

stale running + provider_dispatched_at IS NOT NULL
  -> failed, execution_interrupted_outcome_unknown
```

Thresholds:

```text
queued stale:  300 seconds
running stale: 900 seconds
interval:       60 seconds
```

Both thresholds are above the 120-second maximum DeepSeek timeout and include recovery buffer.

Recovery:

- never calls DeepSeek;
- never creates a replacement Run;
- uses conditional UPDATEs;
- returns queued, before-dispatch and outcome-unknown counts;
- logs counts only, never input or credentials.

### Security exception — HIGH

**FACT:** recovery is implemented as a narrowly scoped `SECURITY DEFINER` SQL function because the
API runtime role is tenant-scoped by RLS and has no global tenant context at startup. The function:

- is executable only by `eaos_app`;
- returns counts only;
- updates only status, error, started_at and completed_at;
- has a fixed search path;
- bypasses RLS by design for system-wide stale-run maintenance.

Normal API reads/writes remain RLS-scoped. This privileged maintenance path must be explicitly accepted
by CTO or replaced with a dedicated recovery role/process before production if strict RLS is required
for every operation.

## 6. FastAPI Lifecycle

**FACT:** `backend/app/main.py:24-73` now:

- creates a background recovery task in non-test environments;
- runs recovery immediately at startup, then every 60 seconds;
- cancels and awaits the task during shutdown;
- disposes the engine after task cancellation;
- does not block API startup.

Test environment (`ENVIRONMENT=test`) does not start the background task.

## 7. Agent State and Status Protection

**FACT:** `ExecutionRunStore.create` now:

- reads the Agent with `SELECT ... FOR UPDATE` in the same transaction as the Run insert;
- checks current status is `active`;
- snapshots the locked Agent revision;
- raises `AgentNotActiveError` otherwise.

Route maps this to HTTP 409 `agent_not_active`.

**FACT:** database status transition trigger enforces:

```text
queued  -> running | failed
running -> succeeded | failed
terminal -> rejected
```

Application stores also use conditional UPDATE:

```text
queued -> running
running -> succeeded
queued/running -> failed
```

## 8. PostgreSQL Tests

**FACT:** `backend/tests/test_execution_reliability.py` was executed against real PostgreSQL using
the actual runtime role and RLS/GUCs:

```text
14 passed in 1.09s
```

Coverage:

```text
idempotent replay / same key same input
idempotency conflict on different input
idempotency conflict on different Agent
different key creates new Run
concurrent duplicate requests -> one Run, one Provider call
dispatch marker committed before Provider
dispatch rejection does not call Provider
disabled Agent cannot create Run
archived Agent cannot create Run
no-key legacy behavior
queued -> failed legal transition
queued -> succeeded illegal transition
terminal -> running illegal transition
stale queued recovery
stale running before-dispatch recovery
stale running outcome-unknown recovery
fresh running not recovered
recovery does not create replacement Runs
concurrent recovery does not duplicate effects
runtime failure persists failed Run with dispatch marker
```

## 9. Regression

**FACT:** full backend suite, default environment (E2 PostgreSQL tests skipped without harness env):

```text
297 passed, 21 skipped
```

The 21 skips are:

```text
14 E2 PostgreSQL tests (separately run: 14 passed)
7 existing F2 PostgreSQL harness tests (not configured)
```

Additional checks:

```text
Ruff:    PASS
Compile: PASS
```

Console source was not changed in E.2. No Console test rerun was performed in this phase.

## 10. Unresolved Issues and Risks

### HIGH — Recovery SECURITY DEFINER RLS exception

System-wide stale recovery needs a privileged path because the app role has no global tenant context.
The implemented function is restricted and count-only, but it bypasses RLS for maintenance updates.
CTO must explicitly accept this exception.

### MEDIUM — Migration 0011 downgrade remains unsafe

`0011` downgrade still restores a constraint that excludes `runtime`; an Agent with runtime config
blocks downgrade. E.2 did not rewrite the historical migration. The checkpoint remains forward-only
unless a preflight/removal procedure is approved.

### MEDIUM — E2 API route not exercised end-to-end

The service and PostgreSQL persistence behavior are tested. The OpenAPI header is verified to include
`Idempotency-Key`. A full HTTP 409 route test with real auth/tenant context was not added in this phase.

### LOW/MEDIUM — Missing explicit tests

Not covered as dedicated E2 tests:

- cross-tenant recovery isolation;
- a true simultaneous Agent lifecycle change during Run creation;
- startup recovery task lifecycle;
- migration 0012 downgrade.

The row-lock, conditional-update and trigger implementations address these paths, but they remain
**UNKNOWN** without dedicated verification.

### Test data

The PostgreSQL tests created test Runs and disabled/archived test Agents in the dev database. RLS has no
delete policy; they were not cleaned up by this phase.

## 11. Git State

```text
HEAD:        1606e26d2f345093544fc162a9838a97ed71d37a
Branch:      master
Staged:      0
Modified:    8 tracked files
Untracked:  133 paths (E.2 artifacts plus prior reports)
Commit:      NOT EXECUTED
Push:        NOT EXECUTED
History:     unchanged
```

No source or test was committed. No `.env` or external API credential was modified. No API key was
access-collected or output.

## 12. Final Assessment

```text
E2_IMPLEMENTATION = PASS
MIGRATION = PASS
IDEMPOTENCY = PASS
RECOVERY = PASS
POSTGRES_INTEGRATION = PASS
REGRESSION = PASS
GIT_COMMIT = NO
GIT_PUSH = NO
```

The implementation closes the primary E.1 gaps with database-backed uniqueness, dispatch tracking,
conditional transitions, Agent row locking and stale-run recovery. The recovery RLS privilege exception
and 0011 rollback limitation require explicit CTO disposition before production rollout.
