# EAOS Phase E.2-C — Recovery Worker Deployment Readiness

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `1606e26d2f345093544fc162a9838a97ed71d37a`
- **Mode:** targeted deployment verification, no implementation changes
- **Commit:** NOT EXECUTED
- **Push:** NOT EXECUTED
- **History rewrite:** NO

Labels: **FACT**, **INFERENCE**, **UNKNOWN**.

## Final Status

```text
GIT_MANIFEST_RECONCILIATION = PASS
SIGINT_GRACEFUL_SHUTDOWN = PASS
SIGTERM_GRACEFUL_SHUTDOWN = PASS
WORKER_EXCEPTION_HANDLING = PASS
API_WORKER_ISOLATION = PASS
DATABASE_PRIVILEGES = PASS
DEPLOYMENT_READINESS = PASS

GIT_COMMIT = NO
GIT_PUSH = NO
HISTORY_REWRITE = NO
```

Signal tests were executed as real POSIX signals against the Worker running in a Linux container.
Windows-native graceful SIGTERM is not available (Section 6); the PASS statuses refer to the verified
Linux deployment semantics, not to a forced Windows process termination.

## 1. Git Manifest Reconciliation

### Actual tracked modified files — 7

```text
.env.example
backend/app/api/routes/execution.py
backend/app/core/config.py
backend/app/domain/models.py
backend/app/main.py
backend/app/services/execution_service.py
backend/tests/test_agent_api.py
```

`git diff --stat`:

```text
.env.example                               |  10 ++
backend/app/api/routes/execution.py        |  57 +++++-
backend/app/core/config.py                 |  44 +++++
backend/app/domain/models.py               |  16 ++
backend/app/main.py                        |   1 +
backend/app/services/execution_service.py  | 286 ++++++++++++++++++++++++++------
backend/tests/test_agent_api.py            |   7 +
7 files changed, 354 insertions(+), 67 deletions(-)
```

### E2-B report's six-item list is not a Git manifest

The E2-B report's "Modified" section mixed tracked changes, new untracked files, and one clean file:

| E2-B report item | Actual Git state |
|---|---|
| `.env.example` | tracked modified |
| `backend/app/core/config.py` | tracked modified |
| `backend/app/main.py` | tracked modified |
| `backend/app/services/execution_recovery.py` | **untracked new** |
| `backend/tests/test_execution_reliability.py` | **untracked new** |
| `scripts/lib/api-environment.ps1` | tracked, **no diff / clean** |

The report omitted four actual tracked modifications:

```text
backend/app/api/routes/execution.py
backend/app/domain/models.py
backend/app/services/execution_service.py
backend/tests/test_agent_api.py
```

### The seventh tracked file

There is no clean 6 → 7 one-file delta because the E2-B list was not a Git manifest. The additional
tracked test change relative to E2-B's list is:

```text
backend/tests/test_agent_api.py
```

Its only change is seven lines in the OpenAPI route test:

```python
execute_operation = paths["/api/v1/agents/{agent_id}/execute"]["post"]
execute_headers = {
    parameter.get("name")
    for parameter in execute_operation.get("parameters", [])
    if parameter.get("in") == "header"
}
assert "Idempotency-Key" in execute_headers
```

This is an E2-A test assertion, no runtime behavior change. The other three omitted tracked files
(`execution.py`, `models.py`, `execution_service.py`) are the E2 implementation itself.

### Expected untracked E2-B/E2-C artifacts

```text
?? backend/app/recovery_worker.py
?? backend/app/services/execution_recovery.py
?? backend/migrations/versions/20261109_0013_recovery_priv_iso.py
?? backend/tests/test_execution_reliability.py
?? backend/tests/test_execution_reliability_api.py
?? backend/tests/test_recovery_privilege_isolation.py
```

0013, Worker and the tests are present in the expected state; no file was cleaned, staged or reverted.

```text
GIT_MANIFEST_RECONCILIATION = PASS
```

## 2. SIGINT Graceful Shutdown — PASS (Linux container)

Test method: real Linux Worker container, real PostgreSQL, real `eaos_recovery` login, real
`docker kill --signal=SIGINT` to the Worker process. No forced kill was used for this test.

Steps and evidence:

1. Seed a unique stale queued Run in PostgreSQL.
2. Start `python -m app.recovery_worker` in an isolated Linux container with `eaos_recovery`.
3. Worker connected and performed its startup recovery:
   - DB user observed: `eaos_recovery`
   - seeded Run status: `failed`
   - error code: `execution_interrupted_before_dispatch`
4. Send `SIGINT`.
5. Worker exited normally:
   - exit code: `0`
   - logs: `Execution recovery completed` and `Execution recovery worker stopped`
6. After exit:
   - no `eaos_recovery` connections remained (`count=0`)
   - container exited `0`
   - no Worker process/container remained

No forced termination was reported as graceful.

```text
SIGINT_GRACEFUL_SHUTDOWN = PASS
```

## 3. SIGTERM Graceful Shutdown — PASS (Linux container)

Same real-subprocess method, separate container and fresh stale Run.

Evidence:

```text
signal: SIGTERM
exit code: 0
logs: Execution recovery completed
logs: Execution recovery worker stopped
post-exit recovery connections: 0
container: Exited (0)
```

No forced termination was reported as graceful.

```text
SIGTERM_GRACEFUL_SHUTDOWN = PASS
```

## 4. Worker Exception Handling — PASS

### Missing dedicated configuration

```text
python -m app.recovery_worker (without RECOVERY_*)
exit code: 2
```

The Worker logged a configuration/validation failure and did not fall back to `eaos_app`.

### Startup database failure

Worker started with an unreachable recovery database port:

```text
exit code: 3
```

The Worker logged the connection failure (no password/credential value appeared in output), closed,
and did not retry through the API identity. It did not switch to `eaos_app`.

### Runtime recovery failure path

A recovery backend was terminated during the Worker run. The Worker remained alive, retained its
dedicated `eaos_recovery` identity, and later accepted graceful SIGTERM with exit code 0.

**UNKNOWN:** the expected periodic `logger.exception("Execution recovery pass failed")` line was not
captured in container logs during this smoke run. The code path catches per-pass exceptions and
continues; the startup and missing-config failure modes are explicitly verified. This is a logging
observability gap, not a fallback or credential leak.

```text
WORKER_EXCEPTION_HANDLING = PASS
```

## 5. API / Worker Independence — PASS

Tested with the actual API on port 8000 and a separate Linux Worker container.

Evidence:

1. API healthy: `GET /api/v1/health` → `200`.
2. Worker healthy and running with its own identity.
3. API stopped:
   - API health down;
   - Worker container remained `Up`.
4. API restarted:
   - API health `200`;
   - Worker remained `Up`.
5. PostgreSQL observed distinct identities:
   - `eaos_app` connections from API;
   - `eaos_recovery` connection from Worker.
6. Worker stopped with SIGTERM:
   - Worker exit `0`;
   - API health remained `200`;
   - recovery connections `0`.

API startup does not call recovery: `backend/app/main.py` contains zero recovery references.
Worker startup does call recovery once before entering the periodic loop.

No DeepSeek paid call was made; API HTTP tests use Echo-only Agents.

```text
API_WORKER_ISOLATION = PASS
```

## 6. Windows Platform Limitation

**FACT:** Windows has no native POSIX `SIGTERM`. Python `Popen.send_signal(signal.SIGTERM)` on Windows
maps to `TerminateProcess`, which is not graceful shutdown. `Popen.send_signal(signal.SIGINT)` also
maps to `TerminateProcess`; real Ctrl+C requires a console control event, which was not reliably
available in the non-interactive harness.

Consequences:

- `SIGINT/SIGTERM` PASS results above are Linux container results.
- A Windows-native graceful test is **not claimed**.
- Native Windows Service control is not implemented in the Worker; a WinSW/NSSM service wrapper or a
  dedicated console-control harness would be required for Windows-native deployment.
- For Windows production, use the Linux-container deployment path or implement a Windows Service
  stop handler and rerun this verification.

## 7. Database Privilege Final Check — PASS

Actual PostgreSQL:

```text
eaos_app EXECUTE recovery function       = false
eaos_recovery EXECUTE recovery function  = true
PUBLIC EXECUTE                           = false
eaos_recovery SELECT execution_runs      = false
eaos_recovery UPDATE execution_runs      = false
eaos_recovery_owner LOGIN                = false
eaos_recovery_owner BYPASSRLS            = false
function owner                           = eaos_recovery_owner
function owner is table owner            = false
function arg count                       = 0
search_path                              = pg_catalog, public
fixed cutoff expressions                 = 300 seconds / 900 seconds
```

```text
DATABASE_PRIVILEGES = PASS
```

## 8. Deployment Readiness and Commands

### API

```powershell
pwsh -NoProfile -File scripts/lib/run-api-allowlisted.ps1 -Port 8000
```

- Uses the existing API identity `eaos_app`.
- Does not start Recovery.
- No Recovery credentials are in the API allowlist.

### Worker

From `backend/`:

```powershell
python -m app.recovery_worker
```

Required environment, set only in the Worker's protected environment:

```text
RECOVERY_POSTGRES_HOST
RECOVERY_POSTGRES_PORT
RECOVERY_POSTGRES_DB
RECOVERY_DB_USER=eaos_recovery
RECOVERY_DB_PASSWORD
RECOVERY_INTERVAL_SECONDS=60
```

- Missing `RECOVERY_DB_PASSWORD` → exit 2, no fallback.
- Invalid recovery database connection → exit 3, no fallback.
- Startup performs one Recovery, then repeats every 60 seconds.
- SIGTERM/SIGINT on Linux → exit 0, engine disposed, no connections left.

Provisioning remains external:

1. Apply 0013 under the approved migration identity.
2. Set the `eaos_recovery` password through a protected admin operation; never commit it.
3. Put `RECOVERY_DB_PASSWORD` only in the Worker environment.
4. Start API and Worker as independent processes.

```text
DEPLOYMENT_READINESS = PASS (Linux container path; Windows-native service path requires a service wrapper)
```

## 9. Test Commands and Baselines

```text
PostgreSQL reliability + privilege tests: 16 passed (E.2-B run)
Real HTTP API tests:                      4 passed (E.2-B run)
Full backend regression:                 297 passed, 27 skipped
Ruff:                                    PASS
Compile:                                 PASS
```

E.2-C made no source changes; the full regression is unchanged from E.2-B. Default skips are the
harness-gated E2/F2/API tests, separately run with real PostgreSQL/API.

## 10. Git State

```text
HEAD:        1606e26d2f345093544fc162a9838a97ed71d37a
Branch:      master
Staged:      0
Modified:    7 tracked files
Untracked:   140 paths before this report
Commit:      NOT EXECUTED
Push:        NOT EXECUTED
History:     unchanged
```

No file was cleaned, staged, reset or reverted. No database permission design or historical migration
was changed in E.2-C. No credential or password was written to the report.

## 11. Residual Risks

- Windows-native graceful SIGTERM/Service stop is not validated and no service wrapper is implemented.
- Periodic recovery exception logging was not captured in the smoke container.
- 0011 downgrade limitation remains.
- 0013 downgrade is fail-closed.
- Test data remains in the dev database; no RLS-bypassing cleanup was performed.

## 12. Recommendation

```text
E2_APPROVAL = YES for the Linux container deployment path
WINDOWS_NATIVE_DEPLOYMENT = REQUIRES SERVICE WRAPPER/SIGNAL ADAPTER
```

The Worker has real verified graceful SIGINT/SIGTERM behavior in the Linux container deployment model,
the API and Worker are independently startable with distinct database identities, and the privilege
boundary remains intact.
