# EAOS Stage 6.0-D.2 — DeepSeek LLM Runtime Integration

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `855028cd12918d5f3fea4ec1bd6681686814e917`
- **Overall stage status:** `PARTIAL`
- **Reason:** no `DEEPSEEK_API_KEY` is present in the environment or `.env`
- **Freeze:** no commit, reset, clean, checkout, or stash was performed

Labels: **FACT**, **INFERENCE**, **TODO**.

## 1. HEAD, Branch, Worktree

**FACT:**

```text
HEAD: 855028cd12918d5f3fea4ec1bd6681686814e917
Branch: master

Before D.2:
Modified: 68
Deleted: 2
Untracked status entries: 208
Untracked files: 219

After D.2 (including this report):
Modified: 68
Deleted: 2
Untracked status entries: 212
Untracked files: 225
```

D.1 dirty/untracked work was preserved. No source was reset or overwritten.

**FACT:** D.1 implementation matched its report: Execution API, Run persistence, Run history, RLS,
and `DeterministicEchoRuntime` were present.

## 2. Files Changed

D.2 source changes: **21 files**.

Backend:

```text
backend/app/core/config.py
backend/app/domain/agent_config.py
backend/app/domain/models.py
backend/app/runtime/base.py
backend/app/runtime/deterministic.py
backend/app/runtime/deepseek.py                 new
backend/app/runtime/factory.py                  new
backend/app/services/execution_service.py
backend/app/schemas/execution_runs.py
backend/app/api/routes/execution.py
backend/migrations/versions/20261108_0011_deepseek_runtime_metadata.py  new
backend/tests/test_agent_config.py
backend/tests/test_deepseek_runtime.py          new
backend/tests/test_execution_runtime.py
```

Configuration/repository:

```text
.env.example
scripts/lib/api-environment.ps1
```

Console/API client:

```text
packages/api-client/src/schemas.ts
apps/console/src/pages/agent-detail-page.tsx
apps/console/src/pages/runs-traces-page.tsx
apps/console/src/pages/agents-page.test.tsx
apps/console/src/lib/api-client.test.ts
```

## 3. Dependencies

**FACT:** no new Python or Node dependency was added.

DeepSeek uses the existing `httpx` dependency. No LangChain, LangGraph, or other Agent framework was
introduced.

## 4. Configuration

Added server-side settings in the existing `AppSettings` model:

```text
DEEPSEEK_API_KEY             SecretStr | None, empty -> None
DEEPSEEK_BASE_URL            default https://api.deepseek.com
DEEPSEEK_MODEL               default deepseek-flash
DEEPSEEK_TIMEOUT_SECONDS     default 60
```

**FACT:**

- `DEEPSEEK_API_KEY` was absent from the process and `.env`.
- `.env` was not modified.
- `.env.example` has empty placeholders.
- `scripts/lib/api-environment.ps1` allowlist now includes the DeepSeek variables so a real key can be
  supplied through the existing secure launcher.
- The key is read only by the server process.
- The key is never written to Agent config, Run input/output, browser responses, or logs.
- Missing key produces `provider_not_configured`; it does not silently fall back to Echo.
- Agent config cannot override Base URL.

**FACT:** the API process currently returns `provider_not_configured` for DeepSeek execution because
no key is available.

## 5. DeepSeek Provider

`DeepSeekRuntime` uses:

```text
POST https://api.deepseek.com/chat/completions
Authorization: Bearer <server env key>
model: deepseek-flash
stream: false
thinking: {"type": "disabled"}
```

Request construction:

```json
{
  "model": "deepseek-flash",
  "messages": [
    {"role": "system", "content": "<validated system_prompt>"},
    {"role": "user", "content": "<message>"}
  ],
  "stream": false,
  "thinking": {"type": "disabled"},
  "temperature": 0.7,
  "max_tokens": 2048
}
```

Behavior:

- single-turn only;
- no client-supplied system role;
- no tools/function calling;
- no multi-turn history;
- no automatic retry;
- no Echo fallback;
- `choices[0].message.content` is the only response content returned;
- `reasoning_content` is never returned to the browser;
- non-`stop` finish reasons fail the Run;
- empty content fails the Run;
- usage comes only from the Provider response;
- missing usage fields persist as `NULL`;
- latency is measured around the HTTP call;
- Provider request ID comes from `x-request-id` or response `id`.

## 6. Agent Configuration Contract

Added optional top-level `runtime` to Agent configuration:

```json
{
  "schema_version": 1,
  "tags": [],
  "declared_tools": [],
  "runtime": {
    "provider": "deepseek",
    "model": "deepseek-flash",
    "system_prompt": "你是一个企业智能助手。",
    "thinking": false,
    "temperature": 0.7,
    "max_tokens": 2048
  }
}
```

Validation:

- `runtime` must be an object;
- unknown runtime keys are rejected;
- provider allowlist: `deepseek`;
- model allowlist: `deepseek-flash`;
- system prompt maximum: 8,000 characters;
- temperature: 0..2;
- max tokens: 1..8,192;
- thinking must be boolean;
- `base_url` and `api_key` are not allowed in Agent config;
- existing `tags` and `declared_tools` remain supported.

**Compatibility:** configurations without `runtime` remain valid and continue to use
`DeterministicEchoRuntime` for D.1 compatibility and development tests. The evaluated Agent was
explicitly configured with `runtime.provider=deepseek`.

**FACT:** a real PATCH with `If-Match` changed the evaluated Agent to DeepSeek config at revision 14,
then activated at revision 15.

## 7. Run Metadata and Migration

Migration:

```text
0011_deepseek_runtime_metadata
down_revision: 0010_exec_run_insert_grant
```

New nullable `execution_runs` columns:

```text
provider
model
provider_request_id
prompt_tokens
completion_tokens
total_tokens
latency_ms
```

Also updated the Agent config DB constraint to allow the validated `runtime` key.

**FACT:** current DB head is `0011_deepseek_runtime_metadata`. Existing D.1 Runs remain readable with
NULL provider/model/usage fields.

No Provider HTTP response body is stored. No API key is stored.

## 8. Transaction and Error Handling

Reused the D.1 independent transaction pattern:

```text
create queued + commit
mark running + commit
DeepSeek HTTP call
succeed -> output + provider/model/request id/usage/latency + completed_at + commit
fail    -> structured error + provider/model + completed_at + commit
```

Provider error mapping implemented and tested:

```text
missing key  -> provider_not_configured
400          -> provider_bad_request
401          -> provider_authentication_failed
402          -> provider_billing_error
429          -> provider_rate_limited
5xx          -> provider_unavailable
timeout      -> provider_timeout
network      -> provider_connection_error
empty output -> provider_empty_response
non-stop     -> provider_incomplete_response
```

No stack traces are returned to users. No retry is performed.

## 9. Tests

**FACT:**

```text
Backend: 297 passed, 7 skipped
Console:  54 passed
Total:   351 passed, 7 skipped
```

The 7 skipped tests are the existing `test_postgres_f2.py` PostgreSQL harness tests, which remain
unconfigured. Live PostgreSQL RLS checks were performed separately (Section 10).

Coverage added:

- DeepSeek request shape;
- system/user messages;
- `thinking: disabled`;
- no client system role;
- model allowlist;
- usage parsing;
- Provider request ID;
- success content parsing;
- `reasoning_content` exclusion;
- empty response;
- non-`stop` finish reason;
- timeout;
- 400/401/402/429/5xx mapping;
- missing API key;
- Agent runtime config validation;
- Echo runtime regression;
- UI natural-language input and history;
- API Run metadata schema.

**Limitations:**

- The MockTransport tests are explicitly mock tests, not real DeepSeek calls.
- No real success Run with Provider usage exists because no key exists.
- Standard PostgreSQL pytest harness remains unconfigured.

## 10. Real PostgreSQL / RLS Verification

As runtime role `eaos_app`:

```text
Without GUCs          = 0 visible runs
Correct tenant GUC    = 5 visible runs
Wrong tenant GUC      = 0 visible runs
```

The 5 rows include 3 legacy D.1 Runs and 2 new DeepSeek failed Runs. This confirms:

- new columns remain under the existing RLS boundary;
- existing Run history is compatible;
- cross-tenant reads are denied.

Actual run metadata:

```text
6f7c9034-c247-413c-8c98-4c662ff337a7 | failed | deepseek | deepseek-flash | NULL tokens | NULL latency | provider_not_configured
f459ef98-06a3-4521-be1e-4ce221cc9c52 | failed | deepseek | deepseek-flash | NULL tokens | NULL latency | provider_not_configured
08b4fdee-81b0-470f-83d8-99d6879d4c37 | succeeded | NULL | NULL | legacy D.1 Run
b0af58ae-6cf8-4736-8607-8140f5fcea70 | failed   | NULL | NULL | legacy D.1 Run
2230504c-5f5e-4bbe-865d-814d902149cf | succeeded | NULL | NULL | legacy D.1 Run
```

## 11. Real DeepSeek API Acceptance

```text
DEEPSEEK_API_KEY_PRESENT = false
REAL_DEEPSEEK_API_TEST = NOT_RUN
REAL_LLM_RESPONSE = NOT_RUN
```

No API key was requested from the user and no key was read into output. No real DeepSeek request was
made. A successful LLM response, Provider request ID, and real token usage therefore cannot be
reported.

## 12. Real Chrome Verification

Real Chrome ran the complete Console/API path:

```text
Login
-> tenant discovery
-> Agents
-> Stage 6 C2 Updated Agent
-> DeepSeek runtime config displayed
-> Execute
-> natural-language input
-> provider_not_configured
-> failed Run persisted
-> Runs tab: 5 records
-> Run detail
-> Logout
```

Evidence:

```text
Active Execute button                    true
Provider text                            deepseek
Model text                               deepseek-flash
System prompt visible                    true
Default natural-language message         present
Execute request                          POST /api/v1/agents/.../execute
Browser request headers                  no DeepSeek API key
Request body                             {"input":{"message":"请用中文介绍..."}}
Run ID                                    6f7c9034-c247-413c-8c98-4c662ff337a7
Run status                                failed
Run provider                              deepseek
Run model                                 deepseek-flash
Run error                                 provider_not_configured
Tokens                                    not reported
Latency                                   not reported
Runs tab and Run detail                   opened
Logout                                    returned to login
```

The browser request header names were only the normal authentication/tenant/browser headers; the
API key was not sent to the browser.

![DeepSeek missing-key Run](docs/screenshots/stage6-0d2-deepseek-failed-no-key.png)

[stage6-0d2-deepseek-failed-no-key.png](docs/screenshots/stage6-0d2-deepseek-failed-no-key.png)

## 13. Deferred

**TODO / explicitly deferred:**

- Real successful DeepSeek call until a key is provisioned.
- Real token usage persistence for a successful LLM Run.
- Real Provider request ID/latency evidence.
- MCP Gateway, Tool Registry, function-calling execution.
- Multi-Agent collaboration, planning loops, autonomous loops.
- Multi-turn memory, RAG, knowledge base, file upload.
- WebSocket streaming, worker/queue, automatic retry, Run cancel.
- Complex cost budgeting.
- Configuring the standard PostgreSQL F2 harness; live RLS checks were used instead.

## 14. Acceptance Matrix

```text
DEEPSEEK_PROVIDER = PASS
REAL_LLM_RESPONSE = NOT_RUN
AGENT_MODEL_CONFIG = PASS
RUN_USAGE_PERSISTENCE = NOT_RUN
RUN_FAILURE_PERSISTENCE = PASS
PROVIDER_ERROR_MAPPING = PASS
SECRET_PROTECTION = PASS
TENANT_RLS = PASS
POSTGRES_TESTS = PARTIAL
CONSOLE_INTEGRATION = PARTIAL
REAL_BROWSER_EXECUTION = PARTIAL
MIGRATION = PASS
TESTS = PASS
LINT = PASS
TYPECHECK = PASS
BUILD = PASS
D2_STATUS = PARTIAL
```

**FACT:** the code and Mock tests are complete enough to call the real Provider as soon as
`DEEPSEEK_API_KEY` is provided to the server environment. No key was fabricated.
