# EAOS Stage 6.0-D.2-R2-C — Real DeepSeek Execution

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Branch:** `master`
- **HEAD:** `855028cd12918d5f3fea4ec1bd6681686814e917`
- **Execution:** one real DeepSeek API call
- **Result:** `PASS`
- **D.2 recommendation:** `PASS`

Labels: **FACT**, **INFERENCE**, **UNKNOWN**.

## Acceptance Matrix

```text
API_PROCESS = PASS
AGENT_ACTIVE = PASS
REAL_DEEPSEEK_REQUEST = PASS
REAL_LLM_RESPONSE = PASS
RUN_PERSISTENCE = PASS
RUN_USAGE_PERSISTENCE = PASS
PROVIDER_REQUEST_ID = PASS
LATENCY_PERSISTENCE = PASS
CONSOLE_REFRESH = PASS
ECHO_COMPATIBILITY = PASS
SECRET_PROTECTION = PASS
RETRY_COUNT = 0
REQUEST_COUNT = 1
```

## 1. Preflight

```text
API PID:          47340
API command:      uvicorn app.main:app --host 127.0.0.1 --port 8000
API health:       HTTP 200
Agent ID:         a4cdfb25-07a7-4d03-8676-e7b82fdf68a1
Agent status:     active
Agent revision:   15
Runtime provider: deepseek
Runtime model:    deepseek-flash
API key present:  YES (presence checked only; value not read)
```

All preflight conditions passed before the request was sent.

## 2. Single Real Request

```text
POST /api/v1/agents/a4cdfb25-07a7-4d03-8676-e7b82fdf68a1/execute
Authorization: Bearer <user access token>
X-Tenant-ID: <current tenant>
Content-Type: application/json
```

Request body:

```json
{
  "input": {
    "message": "请用中文介绍 EAOS 的 Agent 治理、执行和审计能力。"
  }
}
```

The existing D.2 API contract wraps the message in `input`; the request was accepted with HTTP 200.

```text
HTTP status: 200
Request count: 1
Retry count: 0
```

No DeepSeek API Key was present in the request, any request header, the browser, or the Console.

## 3. Real Execution Result

```text
RUN_ID = dfe59768-b417-42af-bd96-b83563c15bb6
STATUS = succeeded
PROVIDER = deepseek
MODEL = deepseek-flash
AGENT_REVISION = 15
PROVIDER_REQUEST_ID = f95159bb-f357-47d9-89c8-8ac3fb46bf9b
PROMPT_TOKENS = 28
COMPLETION_TOKENS = 635
TOTAL_TOKENS = 663
LATENCY_MS = 5034
REQUEST_ID = 3244ecb5-0395-44af-9fff-842b42f56846
TRACE_ID = 47ca2f72-fb2f-414f-8e61-dc6c9dfa8d14
```

Usage consistency:

```text
28 prompt + 635 completion = 663 total
```

The Run output contains a real Chinese answer beginning:

```text
# EAOS 的 Agent 治理、执行与审计能力

EAOS（企业级 Agent 操作系统）围绕 Agent 的"可控、可信、可追溯"目标，构建了治理、执行、审计三位一体的能力体系。
```

Stored content length:

```text
1142 characters
```

This is a real DeepSeek-generated answer, not Echo or Mock. No fallback occurred.

## 4. Database Persistence

Direct database evidence:

```text
dfe59768-b417-42af-bd96-b83563c15bb6
| succeeded
| deepseek
| deepseek-flash
| f95159bb-f357-47d9-89c8-8ac3fb46bf9b
| prompt=28
| completion=635
| total=663
| latency=5034
| agent_revision=15
| output_length=1142
```

Total `execution_runs` count after the request: **6**.

The Run row contains:

- tenant context;
- actor user;
- request and trace IDs;
- Agent revision snapshot;
- real input;
- real output;
- real usage and latency;
- Provider metadata.

## 5. Console Verification

Real Chrome verification without sending another Execute request:

```text
Runs tab count:                  6
New Run visible:                 true
Echo Run visible:                true
Run detail opened:               true
Chinese DeepSeek output visible: true
After browser refresh:           new Run still visible
After browser refresh:           Echo Run still visible
Final Run detail reopened:       true
Browser Execute requests:        0
```

Browser `/runs` request headers contained only normal user/tenant/browser headers; there was no
DeepSeek key header.

![Real DeepSeek Run](docs/screenshots/stage6-0d2-r2c-real-deepseek.png)

[stage6-0d2-r2c-real-deepseek.png](docs/screenshots/stage6-0d2-r2c-real-deepseek.png)

## 6. Echo Compatibility

Historical D.1 Echo Runs remain readable:

```text
2230504c-5f5e-4bbe-865d-814d902149cf | succeeded | provider NULL
b0af58ae-6cf8-4736-8607-8140f5fcea70 | failed    | provider NULL
08b4fdee-81b0-470f-83d8-99d6879d4c37 | succeeded | provider NULL
```

They appeared in the same history UI before and after refresh with the new DeepSeek Run.

## 7. Secret Protection

Checks performed without reading or outputting the key value:

```text
New Run input/output/error contains DEEPSEEK_API_KEY: 0
Historical Run references to DEEPSEEK_API_KEY:         2, both provider_not_configured env-var-name messages, no secret value
Agent configuration contains DEEPSEEK_API_KEY:         0
Browser request headers with DeepSeek/api-key name:    0
DeepSeek API key in Run response:                      NO
DeepSeek API key in Run output:                        NO
DeepSeek API key in report:                            NO
```

The two historical references are the literal environment-variable name in old
`provider_not_configured` error messages, not the credential value. No credential value was exposed
to the browser, database, Agent config, report, or Console.

`SECRET_PROTECTION = PASS`.

## 8. Mutation Boundary

```text
API restarted/stopped by this stage: NO
DeepSeek request count:              1
Automatic retry:                     0
Echo fallback:                       NO
Source files modified:               0
Migration modified:                  0
Agent config modified:               0
ACL modified:                        NO
api.env modified:                    NO
Historical Runs modified:            NO
Git operations:                      NONE
```

The only added artifact is this report and the real Run.

## 9. Final Status

```text
REAL_DEEPSEEK_API_TEST = PASS
REAL_LLM_RESPONSE = PASS
RUN_PERSISTENCE = PASS
RUN_USAGE_PERSISTENCE = PASS
PROVIDER_REQUEST_ID = PASS
LATENCY_PERSISTENCE = PASS
CONSOLE_VERIFICATION = PASS
ECHO_COMPATIBILITY = PASS
SECRET_PROTECTION = PASS
D2_STATUS = PASS
```

The real request succeeded, the Run persisted with real DeepSeek usage and latency, the Console
reloaded the same Run, and Echo history remains compatible. No D.3 work was started.
