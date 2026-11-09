# EAOS Phase E.2-B — Recovery Privilege Isolation

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `1606e26d2f345093544fc162a9838a97ed71d37a`
- **Mode:** implementation + targeted PostgreSQL verification
- **Commit:** NOT EXECUTED
- **Push:** NOT EXECUTED
- **History rewrite:** NO

Labels: **FACT**, **INFERENCE**, **UNKNOWN**.

## Final Status

```text
API_RECOVERY_PRIVILEGE = PASS
WORKER_ROLE_ISOLATION = PASS
FUNCTION_OWNER_LEAST_PRIVILEGE = PASS
FIXED_CUTOFF = PASS
RECOVERY_BEHAVIOR = PASS
TENANT_VERIFICATION = PASS
API_REGRESSION = PASS
POSTGRES_TESTS = PASS
BACKEND_REGRESSION = PASS
RUFF = PASS
COMPILE = PASS

GIT_COMMIT = NO
GIT_PUSH = NO
HISTORY_REWRITE = NO
```

**E2 approval recommendation: YES for this isolation scope, conditional on the deployment/provisioning
steps in Section 10.** One worker shutdown behavior remains UNKNOWN and is listed as a residual test gap.

## 1. Files Changed

Modified:

```text
.env.example
backend/app/core/config.py
backend/app/main.py
backend/app/services/execution_recovery.py
backend/tests/test_execution_reliability.py
scripts/lib/api-environment.ps1
```

New:

```text
backend/app/recovery_worker.py
backend/migrations/versions/20261109_0013_recovery_priv_iso.py
backend/tests/test_recovery_privilege_isolation.py
```

The E.2 business implementation files remain uncommitted and otherwise unchanged.

## 2. Migration

**FACT:**

```text
Revision:       0013_recovery_priv_iso
Down revision:  0012_execution_reliability
Current head:   0013_recovery_priv_iso
```

The migration:

- creates `eaos_recovery_owner` as NOLOGIN;
- creates `eaos_recovery` as LOGIN with no password;
- removes the old `recover_stale_execution_runs(timestamptz,timestamptz)`;
- creates `recover_stale_execution_runs()` with no caller-controlled cutoff;
- alters function owner to `eaos_recovery_owner`;
- revokes PUBLIC and `eaos_app` EXECUTE;
- grants EXECUTE only to `eaos_recovery`;
- grants owner-column SELECT/UPDATE and adds owner RLS policies.

**FACT:** no migration downgrade was executed. `0013` downgrade intentionally raises and fails closed,
so it cannot restore the old vulnerable ACL/signature.

## 3. Role and Privilege Matrix

Actual PostgreSQL:

| Principal | Login | Super | CreateRole | BYPASSRLS | Table SELECT/UPDATE | Function EXECUTE |
|---|---:|---:|---:|---:|---:|---:|
| `eaos_app` | yes | no | no | no | normal API column grants | **no** |
| `eaos_recovery_owner` | no | no | no | no | owner columns only | owner |
| `eaos_recovery` | yes | no | no | no | **no** | **yes** |

**FACT:** `eaos_app` is not a member of `eaos_recovery`; worker is not a member of `eaos_app`.
**FACT:** `eaos_recovery_owner` is not the `execution_runs` table owner.
**FACT:** worker has no direct SELECT/UPDATE on `execution_runs`.

## 4. Function Ownership and ACL

Actual:

```text
Function: recover_stale_execution_runs()
Owner:    eaos_recovery_owner
SECURITY: DEFINER
Config:   search_path=pg_catalog, public
ACL:      eaos_recovery_owner=X/..., eaos_recovery=X/...
PUBLIC:   false
eaos_app: false
Worker:   true
Old 2-arg function: absent
```

The function body:

- computes fixed thresholds internally:
  `now() - 300 seconds` for queued,
  `now() - 900 seconds` for running;
- accepts no cutoff, tenant, SQL identifier, or filter arguments;
- only updates status/error/started_at/completed_at;
- does not touch input/output/identity/provider/usage;
- returns only three counts;
- does not call a Provider;
- does not create replacement Runs.

No arbitrary future-cutoff path remains.

## 5. API / Worker Split

**FACT:** `backend/app/main.py` no longer imports or schedules execution recovery. The API lifespan
starts only the API resources.

**FACT:** `backend/app/recovery_worker.py` is a separate entrypoint. It:

- loads `RecoverySettings` with `RECOVERY_` prefix;
- requires exactly worker identity `eaos_recovery` and a non-empty `RECOVERY_DB_PASSWORD`;
- opens its own engine/session factory;
- verifies `current_user` is `eaos_recovery`;
- runs recovery once at startup (failure exits non-zero);
- runs every 60 seconds afterward;
- handles cancellation and SIGINT/SIGTERM registration;
- disposes its engine on exit;
- has no fallback to `eaos_app` or API settings.

Missing worker config smoke test:

```text
python -m app.recovery_worker (without RECOVERY_*)
exit code 2
```

No fallback occurred.

Worker startup smoke:

```text
eaos_recovery identity connected
worker process remained running for the verification window
worker process was force-stopped after the smoke test
```

**UNKNOWN:** graceful SIGINT/SIGTERM shutdown was not proven end-to-end; the process was stopped
forcibly after the smoke run. The signal-handling code exists but needs a dedicated process-control
test in the deployment environment.

## 6. Recovery Behavior and Two-Tenant Verification

Actual PostgreSQL as `eaos_recovery` using the no-arg function.

New 8-row fixture:

```text
Tenant A and Tenant B, each:
  stale queued
  stale running, no dispatch marker
  stale running, dispatch marker
  fresh running
```

Actual result:

```text
queued=2, before_dispatch=2, outcome_unknown=2
```

Statuses:

- stale queued → failed `execution_interrupted_before_dispatch`
- stale running no marker → failed before dispatch
- stale running with marker → failed `execution_interrupted_outcome_unknown`
- fresh running → remained running
- both tenants processed
- repeated call → `0,0,0`, no extra side effects
- no replacement Runs
- business fields unchanged (only allowed fields updated)

Normal API role remains tenant-scoped by RLS; recovery is a system maintenance function owned by a
non-login role and executable only by the dedicated worker login.

## 7. Tests

### PostgreSQL role/privilege tests

```text
backend/tests/test_recovery_privilege_isolation.py
2 passed
```

Verifies:

- app EXECUTE denied;
- worker EXECUTE allowed;
- PUBLIC denied;
- worker no table SELECT/UPDATE;
- no role membership;
- owner NOLOGIN/no superuser/no createrole/no bypassrls;
- worker LOGIN/no superuser/no bypassrls;
- owner is not table owner;
- function has no arguments and correct owner/search_path.

### E.2 recovery/idempotency PostgreSQL tests

```text
backend/tests/test_execution_reliability.py
14 passed
```

Recovery uses the dedicated worker connection; idempotency and dispatch tests remain intact.

### Real HTTP API tests

```text
backend/tests/test_execution_reliability_api.py
4 passed
```

Real FastAPI, Keycloak Bearer, tenant context and PostgreSQL; Echo-only Agents, no DeepSeek call.

### Full backend regression

```text
pytest -q backend/tests
297 passed, 27 skipped
```

Skipped: 14 E2 reliability + 2 privilege + 4 HTTP API + 7 F2 tests, all of which were separately run
with real PostgreSQL/API except the normal default-skip conditions.

### Ruff / compile

```text
Ruff:    PASS
Compile: PASS
```

Console unchanged and not rerun.

## 8. Security Assessment

```text
SECURITY_DEFINER = ACCEPTABLE
```

The previous high-risk path is closed:

- app cannot execute recovery;
- app has no worker membership;
- worker cannot read/update tables directly;
- owner cannot log in and cannot bypass RLS;
- caller cannot supply time filters;
- function is fixed to 300/900 seconds;
- PUBLIC has no EXECUTE;
- old two-argument function is gone.

Residual system-level exception: `eaos_recovery_owner` has RLS policies covering all tenants and
column-level update rights, but it is NOLOGIN and only reachable through the function owned by that
role. This is a deliberate system-maintenance boundary, not API runtime privilege.

## 9. Remaining Risks

- **UNKNOWN:** graceful worker SIGINT/SIGTERM shutdown not exercised end-to-end.
- **KNOWN:** migration 0011 downgrade remains incompatible with runtime-configured Agents.
- **KNOWN:** 0013 downgrade is fail-closed; reverse migration is not automatic.
- **KNOWN:** recovery function intentionally spans tenants via its non-login owner.
- **KNOWN:** test data remains in the dev DB; RLS has no DELETE policy.
- Role creation requires CREATEROLE/superuser in deployment; this environment has it via `eaos`, but
  restricted deployments must pre-provision the roles.

## 10. Deployment / Provisioning

Required external steps, not encoded with a password in the repository:

1. Apply migration `0013_recovery_priv_iso` under the approved migration identity.
2. Set the `eaos_recovery` LOGIN password via a protected admin operation, for example an interactive
   `ALTER ROLE eaos_recovery PASSWORD ...` that is not logged or committed.
3. Put `RECOVERY_DB_PASSWORD` only in the worker's protected environment; never in Git or the API env.
4. Run the worker from the backend environment:
   `python -m app.recovery_worker`.
5. Keep API and worker as independent processes. API does not start recovery.
6. Do not grant `eaos_recovery` table privileges, BYPASSRLS, or API-role membership.
7. Do not execute 0013 downgrade; use a reviewed forward/compensating procedure.

## 11. Git State

```text
HEAD:        1606e26d2f345093544fc162a9838a97ed71d37a
Branch:      master
Staged:      0
Modified:    7 tracked files
Untracked:   139 paths (implementation/test/report artifacts and prior reports)
Commit:      NOT EXECUTED
Push:        NOT EXECUTED
History:     unchanged
```

No `.env`, API key, external credential, or recovery password was written to the repository or report.

## 12. Recommendation

```text
E2_APPROVAL = YES (conditional on deployment provisioning and worker signal shutdown verification)
```

The E.2-A HIGH issue is resolved: API and recovery privileges are separated, the function has fixed
cutoffs, app access is revoked, worker access is minimal, and PostgreSQL/API regression tests pass.
