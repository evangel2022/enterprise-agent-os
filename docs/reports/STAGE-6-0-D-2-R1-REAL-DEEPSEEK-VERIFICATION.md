# EAOS Stage 6.0-D.2-R1 — Real DeepSeek Verification

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `855028cd12918d5f3fea4ec1bd6681686814e917`
- **Stage type:** runtime acceptance only
- **Result:** `NOT_RUN`
- **D.2 status remains:** `PARTIAL`

Labels: **FACT**, **INFERENCE**, **TODO**.

## 1. Scope Guard

**FACT:** no business source code, migration, Agent config, `.env`, or browser application was changed
for this verification. This report is the only added artifact.

No Git commit or destructive Git operation was performed. No model request was sent and no retry was
attempted.

## 2. Runtime Environment Check

### API launcher

The host API is started through:

```text
scripts/lib/run-api-allowlisted.ps1
```

It loads an allowlisted environment from:

```text
C:\ProgramData\EAOS\config\api.env
```

The allowlist includes the DeepSeek settings. The launcher clears inherited environment variables
before starting Uvicorn and never prints values.

### Current API process

```text
PID: 47528
Started: 2026-11-08 22:54:41 +08:00
Command: uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Key presence

Only boolean presence was inspected; no value was read, printed, or stored.

```text
Current shell DEEPSEEK_API_KEY:       false
Repository .env DEEPSEEK_API_KEY:     false
Protected api.env DEEPSEEK_API_KEY:   false
Protected api.env last write:         2026-11-06T19:45:33+08:00
```

The protected API env file predates the API process and contains no DeepSeek key entry. The API
launcher only supplies keys from that allowlisted file, so there is no server-side key available to
the running API.

**INFERENCE:** the running API cannot produce a configured DeepSeek request. The absence of a key was
not inferred from the current PowerShell window alone; all server-side sources were checked, and the
actual API process was not exercised with a model request.

## 3. Existing Runtime State

**FACT:** Alembic head:

```text
0011_deepseek_runtime_metadata (head)
```

**FACT:** evaluated Agent:

```text
Agent ID: a4cdfb25-07a7-4d03-8676-e7b82fdf68a1
Status: active
Revision: 15
Runtime provider: deepseek
Runtime model: deepseek-flash
Max tokens: 2048
```

No Agent config change was needed or made.

**FACT:** current execution_runs count is 5. The newest rows are prior D.2 missing-key failures:

```text
6f7c9034-c247-413c-8c98-4c662ff337a7 | failed | deepseek | provider_not_configured
f459ef98-06a3-4521-be1e-4ce221cc9c52 | failed | deepseek | provider_not_configured
```

These are historical D.2 failures, not evidence for this R1 real-API acceptance.

## 4. Real DeepSeek Call

```text
REAL_DEEPSEEK_API_TEST = NOT_RUN
```

No request was sent to:

```text
POST /api/v1/agents/{id}/execute
```

No DeepSeek HTTP request was made. No response body exists for this run.

```text
RUN_ID = none
PROVIDER = none
MODEL = none
STATUS = none
PROVIDER_REQUEST_ID = none
PROMPT_TOKENS = none
COMPLETION_TOKENS = none
TOTAL_TOKENS = none
LATENCY_MS = none
```

## 5. Verification Matrix

```text
REAL_DEEPSEEK_API_TEST = NOT_RUN
REAL_LLM_RESPONSE = NOT_RUN
RUN_PERSISTENCE = NOT_RUN
RUN_USAGE_PERSISTENCE = NOT_RUN
CONSOLE_VERIFICATION = NOT_RUN
SECRET_PROTECTION = PASS
```

### Why each is NOT_RUN

- **REAL_DEEPSEEK_API_TEST:** no server-side API key.
- **REAL_LLM_RESPONSE:** no real Provider response.
- **RUN_PERSISTENCE:** no new run was created for R1; existing rows are prior failures.
- **RUN_USAGE_PERSISTENCE:** no real usage payload.
- **CONSOLE_VERIFICATION:** no new Run to reload and inspect in the browser. The app was not started
  for this verification.

### Secret protection

**FACT:** no API key is present in the inspected server-side sources. No key was sent to the browser,
written to a Run, returned by an API response, logged, or included in this report.

`SECRET_PROTECTION = PASS` means no secret was exposed during this check; it is not a real-provider
response validation.

## 6. Browser Verification

```text
CONSOLE_VERIFICATION = NOT_RUN
```

Vite listener count: `0`. No browser was opened for this R1 check because there is no new real Run to
verify. Prior D.2 no-key failure screenshots are not reused as successful real-API evidence.

## 7. Required Blocking Condition

**FACT:** a real DeepSeek key must be injected into the protected server-side API environment:

```text
C:\ProgramData\EAOS\config\api.env
```

as:

```text
DEEPSEEK_API_KEY=<server-side secret>
```

Then the API must be restarted through the existing allowlisted launcher so the process inherits the
new value. The key must not be provided in chat, written to `.env`, committed to Git, or exposed to
the browser.

**TODO:** after secure injection and restart, re-run this acceptance once with the existing Active
Agent and message:

```text
请用中文介绍 EAOS 的 Agent 治理、执行和审计能力。
```

Only then can the following be marked PASS:

```text
REAL_DEEPSEEK_API_TEST
REAL_LLM_RESPONSE
RUN_PERSISTENCE
RUN_USAGE_PERSISTENCE
CONSOLE_VERIFICATION
```

## 8. Final Status

```text
D2_R1_STATUS = NOT_RUN
D2_STATUS = PARTIAL
```

No code or Provider behavior was changed to mask the missing key. No Echo or Mock response was
reported as a real DeepSeek result.
