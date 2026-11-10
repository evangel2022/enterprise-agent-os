# Design — Phase E.4-2D Investor Demo Freeze & Reproducibility

## Frozen path

The approved demo path is:

```text
Overview → Agent Registry → Agent Lifecycle → Runtime Execution → Global Runs → Unknown Outcome safety
```

The full browser lifecycle regression uses the existing authenticated Playwright fixture and real
Agent/Run/Event APIs. It creates one uniquely named Agent per run, performs four lifecycle transitions,
executes through the server-owned deterministic runtime, filters Global Runs, and opens the corresponding
Run detail. It does not mock lifecycle or runtime API calls.

## Unknown Outcome boundary

The existing safety regression deliberately route-mocks failed history and the execute response because
the public API cannot safely manufacture a real Provider-unknown outcome. The test verifies:

- opening the confirmation sends no execute request;
- Cancel sends no execute request;
- only explicit confirm sends one execute request;
- no automatic retry.

This is explicitly a UI-safety boundary test, not a claim of a real unknown Provider outcome.

## Runtime and latency

`DeterministicEchoRuntime` measures only its own `perf_counter()` section and computes
`max(0, int(elapsed * 1000))`. A sub-millisecond deterministic execution therefore reports `0 ms`.
It excludes queueing, DB transactions, HTTP, and index work.

The Console `formatRunDuration` prefers `completed_at - started_at` from persisted Run timestamps, which
includes runtime and service/DB overhead. Consequently API `latency_ms=0` and UI duration (for example
`16 ms`) are different measurements, not inconsistent data.

## Deterministic configuration

The Agent configuration validator accepts explicit `runtime.provider=deepseek` only. The server selects
`DeterministicEchoRuntime` when no runtime block exists. Explicit deterministic configuration is therefore
`BLOCKED` without a backend config-contract change; the fixed demo Agent intentionally uses the server
default and its persisted Run remains the source of truth.

## Package

`docs/investor-demo/` contains:

- `README.md` — prerequisites and startup;
- `DEMO-SCRIPT.md` — 5–8 minute Chinese walkthrough;
- `CAPABILITIES.md` — available/partial/deferred;
- `DEMO-DATA.md` — frozen IDs, events, runs, risk examples and runtime boundary.

No credentials are included.
