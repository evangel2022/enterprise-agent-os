# EAOS Demo Data

## Frozen successful path

```text
Tenant:
Local Agent Registry Tenant
tenant_id: 0d3e8b77-7734-429e-ba97-5d0e54cf2b6a

Demo Agent:
name: Supplier Risk Review Agent
agent_id: 72ac78af-73a7-4d19-8b5c-ba28f46b14b5
slug: supplier-risk-review-e4-2c-1794242761335
type: workflow
risk: medium
current status: active
current revision: 4
runtime config: absent
effective runtime: deterministic / deterministic-echo
```

Lifecycle events:

```text
created    revision 1  null -> draft
activated  revision 2  draft -> active
disabled   revision 3  active -> disabled
activated  revision 4  disabled -> active
```

Successful Run:

```text
run_id: ffef1e37-1f75-4687-808b-61b8ab945548
status: succeeded
agent_revision: 4
provider: deterministic
model: deterministic-echo
created_at: 2026-11-09T16:46:05.012317Z
completed_at: 2026-11-09T16:46:05.041053Z
latency_ms: 0
```

The API execution returned a deterministic echo output. It did not call a paid external LLM.

## Risk examples

Unknown Outcome:

```text
run_id: bfa21d2c-cc6f-4e73-ae72-b073626eae13
error.code: execution_interrupted_outcome_unknown
```

Before dispatch:

```text
run_id: 82202221-bd87-4795-9ac0-6b7702771a71
error.code: execution_interrupted_before_dispatch
```

These are existing controlled records used to demonstrate safe risk messaging. Do not create real
Provider failures to make the demo more dramatic.

## Demo Agent creation

Use the UI **New agent** form. The form supports Name, Slug, Description, Agent Type and Risk Level.
For a repeatable lifecycle demonstration, use a unique new Agent; do not mutate the frozen Agent above.

The desired business content:

```text
Name:
Supplier Risk Review Agent

Description:
Reviews supplier risk signals and produces structured recommendations for
procurement review. It does not independently approve payments or modify
supplier records.
```

## Runtime configuration note

The current Agent configuration contract accepts only `deepseek` for an explicit
`configuration.runtime.provider`. The deterministic runtime is selected by the server only when no
runtime block is configured. Therefore a demo Agent cannot explicitly declare `deterministic` through
the current UI/API without a backend schema change. Do not attempt to patch the database or bypass
validation.

The fixed demo Agent uses this server default and its run is real. If an explicit provider is required
for a future demo, it is a separately approved backend capability change.

## Test data

The lifecycle regression test creates a unique Agent with an `Investor Lifecycle ...` name/slug and a
real deterministic Run. It is test data, not the frozen demo Agent. Existing test records are not
deleted.

## Screenshots

```text
docs/investor-demo/screenshots/rehearsal-final-overview.png
docs/investor-demo/screenshots/rehearsal-final-agent-detail.png
docs/investor-demo/screenshots/rehearsal-final-lifecycle-evidence.png
docs/investor-demo/screenshots/rehearsal-final-global-runs.png
docs/investor-demo/screenshots/rehearsal-final-run-detail.png
docs/investor-demo/screenshots/rehearsal-final-unknown-outcome.png
docs/investor-demo/screenshots/rehearsal-final-unknown-run-detail.png
docs/investor-demo/screenshots/rehearsal-final-before-dispatch.png
```

Screenshots were captured from the real Console using an authenticated browser session. They contain
no credentials or tokens.

