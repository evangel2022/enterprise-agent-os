# EAOS Stage 6.0-D.2-R2-B — Credential Injection & API Restart

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `855028cd12918d5f3fea4ec1bd6681686814e917`
- **Stage result:** `BLOCKED`
- **Reason:** credential already exists; expected PID no longer exists; no injection or restart performed
- **DeepSeek request:** NOT SENT
- **New Run:** NONE

Labels: **FACT**, **INFERENCE**, **UNKNOWN**.

## Required Results

```text
CREDENTIAL_PRESENCE = PASS (pre-existing external)
API_OLD_PROCESS_STOPPED = NOT_RUN
API_NEW_PROCESS_STARTED = PASS (external, allowlisted launcher)
API_PORT_8000_LISTENING = PASS
API_HEALTH = PASS
API_CONFIG_RELOADED = UNKNOWN
KEY_VALUE_EXPOSED = NO
SOURCE_FILES_MODIFIED = 0
AGENT_CONFIG_MODIFIED = 0
MIGRATION_MODIFIED = 0
```

## 1. Injection Script Was Not Run

**FACT:** before running the supplied injection script, the protected file already contained exactly one
non-empty:

```text
DEEPSEEK_API_KEY
```

The supplied script has an intentional guard:

```text
if ($content -match '(?m)^DEEPSEEK_API_KEY=') {
    throw "DEEPSEEK_API_KEY already exists; stop and inspect configuration"
}
```

Therefore the script would have aborted. No `Read-Host` was executed, no key was read, and no content was
appended.

**FACT:** protected config metadata:

```text
Path: C:\ProgramData\EAOS\config\api.env
Key present: YES
Key entry count: 1
Last write: 2026-11-08T23:33:07.4402342+08:00
```

No key value was read, printed, copied, hashed, or stored in this report.

## 2. Stop Step Was Not Run

**FACT:** the expected PID from the R2-A report is no longer present:

```text
Expected PID: 47528
Exists: NO
```

**FACT:** port 8000 is currently held by a different process:

```text
PID: 47340
Started: 2026-11-08 23:41:51 +08:00
Command: python.exe ...\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

The supplied stop script would have failed at:

```text
if (-not $p) {
    throw "Expected API PID not found; stop and re-identify process"
}
```

In accordance with the instruction, I stopped the stage. I did not use a broad process match and did not
force-stop anything.

No API process was stopped or restarted by this run.

## 3. Current API Process

**FACT:** actual process chain for the current port-8000 listener:

```text
PID 47340  python.exe ...\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
PID 37812  python.exe ...\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
PID 8428   uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
PID 28168  uv.exe run --directory backend uvicorn app.main:app --host 127.0.0.1 --port 8000
PID 29972  pwsh.exe -NoProfile -File E:\...\scripts\lib\run-api-allowlisted.ps1 -Port 8000
PID 47432  powershell.exe
```

**FACT:** the current API is therefore already running through the existing allowlisted launcher.

**FACT:** the current API process started at `2026-11-08 23:41:51 +08:00`, after the protected key was
written at `2026-11-08 23:33:07 +08:00`.

**INFERENCE:** the current API was restarted externally after the credential was written. This is
supported by the process chain and timestamps, but the key was not directly inspected in the running
process environment.

## 4. Health and Config Reload

**FACT:** port 8000 is listening.

**FACT:** health check:

```text
GET http://127.0.0.1:8000/api/v1/health -> HTTP 200
```

**UNKNOWN:** `API_CONFIG_RELOADED` is not directly proven. The allowlisted launcher parent starts after
the key was written and the API is healthy, but no direct process-environment inspection or actual
DeepSeek request was permitted in this stage. The stage therefore does not claim `PASS` for config
reload.

No DeepSeek request was sent, so this unknown cannot be converted into a real-API PASS in R2-B.

## 5. Mutation and Secret Checks

```text
Config injected by this run: NO (already existed)
Config content modified by this run: NO
ACL modified: NO
API stopped by this run: NO
API the launcher started by this run: NO
DeepSeek request sent: NO
Agent executed: NO
New execution_runs row created: NO
Browser started: NO
Business source modified: 0
Agent config modified: 0
Migration modified: 0
Key value exposed: NO
```

The protected file's last-write time remained `2026-11-08T23:33:07+08:00` during this inspection.

No business source, migration, `.env`, Agent config, or ACL was changed.

## 6. Why R2-B Is Not Accepted

The stage's own safety rules take precedence:

1. The credential guard says an existing key must stop the injection.
2. The stop guard says a changed PID must stop before stopping the process.
3. I did not use a broad process matcher or force kill.

Therefore this run did not perform:

- credential injection;
- old-process stop;
- new launcher start.

The API currently listening is an externally restarted process. It must not be represented as a
process started by this stage.

## 7. Current Status

```text
R2_B_STATUS = BLOCKED
D2_R1_REAL_TEST = NOT_RUN
D2_STATUS = PARTIAL
```

No real DeepSeek call, no token usage, and no new Run exist for this R2-B attempt.

**TODO:** CTO should decide whether to accept the externally provisioned key and externally restarted
allowlisted API, then authorize the single real DeepSeek request. If the API restart must be attributed
to this run, first re-identify the current PID and re-issue a matching restart instruction. Do not expose
or resend the key.

No next-stage action was taken automatically.
