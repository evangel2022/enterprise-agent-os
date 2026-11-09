# EAOS Phase E.2-A — Targeted Security & API Verification

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `1606e26d2f345093544fc162a9838a97ed71d37a`
- **Mode:** targeted read-only security/API verification
- **New test file:** `backend/tests/test_execution_reliability_api.py`
- **New report:** this file
- **Git commit/push:** NONE

Labels: **FACT**, **INFERENCE**, **UNKNOWN**.

## Final Status

```text
SECURITY_DEFINER = NOT_ACCEPTABLE
IDEMPOTENCY_NULL_SAFETY = PASS
RECOVERY_TENANT_VERIFICATION = PASS
HTTP_API_TESTS = PASS
POSTGRES_VERIFICATION = PASS
BACKEND_REGRESSION = PASS
RUFF = PASS
COMPILE = PASS

SOURCE_CHANGES = NONE
MIGRATION_CHANGES = NONE
GIT_COMMIT = NO
GIT_PUSH = NO
```

**E2 approval recommendation: NO, until the SECURITY DEFINER privilege boundary is corrected.**

## 1. Git Baseline

**FACT:**

```text
HEAD:        1606e26d2f345093544fc162a9838a97ed71d37a
Branch:      master
Staged:      0
Modified:    8 tracked files (E.2 implementation)
Untracked:   135 paths before this report
```

No Git commit, push, reset, clean, stash, rebase, amend, or history modification was executed.

## 2. SECURITY DEFINER — NOT ACCEPTABLE

### Actual PostgreSQL metadata

**FACT:**

```text
Function:    public.recover_stale_execution_runs(timestamptz,timestamptz)
Owner:       eaos
SECURITY:    DEFINER
proconfig:   search_path=pg_catalog, public
ACL:         eaos=X/eaos, eaos_app=X/eaos
PUBLIC:      false
eaos_app:    true
owner:       true
Other roles: no execute ACL entries
```

### Function body

**FACT:** the function contains only fixed PL/pgSQL, no dynamic SQL, no caller-controlled identifiers,
and no statements against another table. It updates only:

```text
status
error
started_at
completed_at
```

No `input`, `output`, `actor_user_id`, `agent_id`, `tenant_id`, `provider`, or usage fields are changed.

The function returns only three counts.

### Least-privilege failure

**FACT:** the function accepts two caller-supplied `TIMESTAMPTZ` arguments and does not validate or
clamp them.

**FACT:** the API runtime role has EXECUTE. The function is `SECURITY DEFINER` and therefore bypasses
RLS for all tenants.

**FACT:** a rolled-back probe with:

```text
now() + interval '1 day'
```

as both cutoffs caused the function to select all currently running rows (10 in the probe), including
fresh test rows. The transaction was rolled back, so no persistent data changed.

**FACT:** ordinary FastAPI request paths do not call this function directly. The only application call
site is:

```text
backend/app/services/execution_recovery.py:58
```

and lifecycle scheduling in `backend/app/main.py:54-73`.

**INFERENCE:** a compromised application process, or any code path able to execute SQL as `eaos_app`,
can call this function with future timestamps and mark every queued/running Run in every tenant as
failed. The fact that it returns counts does not provide least privilege. This is not acceptable under
the E.2 requirement to preserve Tenant RLS and least privilege.

### Minimal correction proposal

Do not modify until CTO approves. Minimum safe options:

1. **Remove caller-supplied timestamps** and compute fixed thresholds inside the function from `now()`:
   `now() - interval '300 seconds'` and `now() - interval '900 seconds'`.
2. Or clamp inputs:
   `LEAST(queued_before, now() - interval '300 seconds')` and
   `LEAST(running_before, now() - interval '900 seconds')`.
3. Stronger isolation: revoke EXECUTE from `eaos_app` and run recovery under a dedicated, non-API
   recovery role/process with narrowly scoped privileges.
4. Add a regression test proving future cutoffs recover zero rows.

Options 1/2 prevent arbitrary future cutoff but do not eliminate cross-tenant maintenance privilege.
Option 3 is required if strict tenant RLS is mandatory for every database operation.

## 3. Idempotency NULL Safety — PASS

**FACT:** actual PostgreSQL schema:

```text
tenant_id       uuid        NOT NULL
actor_user_id   uuid        NOT NULL
idempotency_key varchar     NULL
```

Actual unique index:

```sql
CREATE UNIQUE INDEX uq_execution_runs_idempotency
ON public.execution_runs (tenant_id, actor_user_id, idempotency_key)
WHERE idempotency_key IS NOT NULL;
```

**FACT:** PostgreSQL permits multiple NULL values in a normal unique index, but the partial predicate
excludes NULL keys, and both tenant/actor are NOT NULL. Therefore:

- same tenant/actor/key is unique;
- NULL actor cannot create a duplicate because actor is NOT NULL;
- NULL idempotency keys are outside the idempotency contract and remain legacy behavior.

**FACT:** the application context requires a user UUID; the database enforces `actor_user_id NOT NULL`
and its users FK. No application-only actor guarantee is needed to satisfy the index predicate.

```text
IDEMPOTENCY_NULL_SAFETY = PASS
```

## 4. Recovery Cross-Tenant Verification — PASS (functional)

Actual PostgreSQL, actual `eaos_app` execution role. Two tenants and two Agents were seeded with eight
test Runs:

```text
Tenant A (current tenant):
  stale queued
  stale running, no dispatch marker
  stale running, dispatch marker
  fresh running

Tenant B (test fixture):
  stale queued
  stale running, no dispatch marker
  stale running, dispatch marker
  fresh running
```

Actual result:

```text
recovery counts: queued=5, before_dispatch=2, unknown=2
```

The queued count includes earlier reliability-test queued fixtures outside this eight-row fixture; all
target rows behaved correctly:

- stale queued → failed / `execution_interrupted_before_dispatch`
- stale running, no marker → failed / `execution_interrupted_before_dispatch`
- stale running, marker → failed / `execution_interrupted_outcome_unknown`
- fresh running → remained running
- both tenants were processed
- repeated recovery returned zero counts and had no extra side effects
- input/actor/provider/model were unchanged; only allowed fields changed
- no replacement Runs were created

Normal RLS reads remained tenant-scoped:

```text
tenant A scoped count: 105
tenant B scoped count: 0 (no membership for that user)
```

The recovery function itself is global by design; see Section 2 for the privilege problem.

```text
RECOVERY_TENANT_VERIFICATION = PASS
```

Test data was not deleted because RLS has no delete policy. Do not bypass permissions to clean it.

## 5. HTTP API Tests — PASS

New file:

```text
backend/tests/test_execution_reliability_api.py
```

Tests use the real running FastAPI server, Keycloak Bearer token, real tenant context and real
PostgreSQL. They create Echo-only test Agents (no DeepSeek call).

Executed result:

```text
4 passed in 0.90s
```

Verified:

1. first request with `Idempotency-Key` returns a succeeded Run;
2. same key + same Agent/input returns the same Run;
3. same key + different input returns HTTP 409;
4. same key + different Agent returns HTTP 409;
5. different key creates a new Run;
6. no key preserves legacy behavior;
7. disabled and archived Agents return HTTP 409 `agent_not_active`;
8. random other tenant returns HTTP 403;
9. response has no `api_key`, `authorization`, or `secret` text; output is Echo.

**UNKNOWN:** actual cross-tenant Run reading with a second tenant membership was not executed; the
test used an unauthorized tenant context and observed 403. Normal RLS scoped reads were separately
verified.

## 6. Test Commands and Results

### PostgreSQL reliability suite

```text
pytest -q backend/tests/test_execution_reliability.py
14 passed in 1.14s
```

### Real HTTP API suite

```text
pytest -q backend/tests/test_execution_reliability_api.py
4 passed in 0.90s
```

### Full backend regression

```text
pytest -q backend/tests
297 passed, 25 skipped
```

Skipped:

```text
14 E2 PostgreSQL tests (separately run: 14 passed)
4 E2 HTTP API tests (separately run: 4 passed)
7 F2 PostgreSQL harness tests (not configured)
```

### Ruff / compile

```text
ruff check backend/app backend/tests backend/migrations: PASS
compileall backend/app backend/migrations: PASS
```

Console was not changed or rerun.

## 7. Risks and Required Changes

### BLOCKER — SECURITY DEFINER least privilege

**Required before E2 approval:**

- remove caller-controlled cutoff values or clamp to approved lower bounds;
- preferably execute recovery under a non-API, dedicated role;
- prove future cutoff cannot affect fresh Runs;
- re-review ACL and tenant-wide maintenance authority.

Do not approve E.2 as-is under strict RLS/least-privilege requirements.

### MEDIUM — 0011 downgrade limitation remains

No migration changes were made in E2-A. The existing 0011 downgrade still fails for runtime-configured
Agents.

### LOW/UNKNOWN

- True second-tenant API Run read with a real membership not tested.
- Startup recovery task lifetime not integration-tested.
- Test data remains in the dev DB.
- No migration downgrade executed.

## 8. Final Decision

```text
SECURITY_DEFINER = NOT_ACCEPTABLE
IDEMPOTENCY_NULL_SAFETY = PASS
RECOVERY_TENANT_VERIFICATION = PASS
HTTP_API_TESTS = PASS
POSTGRES_VERIFICATION = PASS
BACKEND_REGRESSION = PASS
RUFF = PASS
COMPILE = PASS

SOURCE_CHANGES = NONE
MIGRATION_CHANGES = NONE
GIT_COMMIT = NO
GIT_PUSH = NO
```

**Recommendation: do not approve E.2 for production until the SECURITY DEFINER scope is corrected.**
No fix was applied and no migration, permission, or source implementation was changed in this phase.
