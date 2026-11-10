# Proposal — Phase E.4-2D Investor Demo Freeze & Reproducibility

**Change ID:** `phase-e-4-2d-investor-demo-freeze-reproducibility`

## Why

E.4-2C proved the investor path manually. The demo now needs repeatable verification, frozen data
documentation, operational runbooks, and explicit boundaries for the deterministic runtime and
Unknown Outcome safety.

## What Changes

- Add a real-authenticated Playwright lifecycle/E2E regression that creates one unique Agent and goes
  through Draft → Active → Disabled → Active → deterministic execution → Global Runs → Run detail.
- Retain and strengthen the existing Unknown Outcome safety test.
- Freeze and document the approved Agent/Run/event/risk data.
- Add `docs/investor-demo/` with startup, script, capabilities and data facts.
- Document latency semantics: provider `latency_ms` is the deterministic adapter timer, while the UI
  duration uses persisted `started_at`/`completed_at`.
- Document that explicit deterministic runtime configuration is blocked by the current Agent config
  contract (only `deepseek` is accepted); the deterministic runtime remains the no-runtime server default.

## Non-Goals

- No backend/API/schema/migration change.
- No RBAC/RLS/Provider protocol/Recovery/Idempotency change.
- No paid LLM call.
- No automatic demo Agent creation.
- No deletion of historical test records.
