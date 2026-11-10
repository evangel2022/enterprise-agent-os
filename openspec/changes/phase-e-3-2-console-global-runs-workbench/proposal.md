# Proposal — Phase E.3-2 Console Global Runs Workbench & Idempotent Execution

**Change ID:** `phase-e-3-2-console-global-runs-workbench`

## Why

E.3-1 exposes tenant-scoped global Run list/detail APIs, but the Console still composes execution
history per Agent and the API client cannot send an Idempotency-Key. Operators need one URL-addressable
Runs workspace and safe handling of unknown Provider outcomes.

## What Changes

- Add optional `idempotencyKey` support to the typed API client and Console execution mutation.
- Generate a new key for each explicit user execution operation; pass it through mutation variables so
  a transport retry reuses the same key.
- Replace the Agent-scoped Runs page with tenant-scoped `GET /api/v1/runs` list/filter/cursor UI.
- Add `/runs/:runId` detail route backed by `GET /api/v1/runs/{run_id}`.
- Add explicit status presentation for:
  - `execution_interrupted_before_dispatch`
  - `execution_interrupted_outcome_unknown`
- Require a risk confirmation before executing from an Agent page when a loaded prior Run has unknown
  outcome.
- Add Vitest coverage for API headers, global runs filters/pagination, detail route, and unknown
  outcome warning/confirmation.
- Update the navigation availability for Runs & Traces.

## Non-Goals

- Backend API or database changes.
- New RBAC permission.
- Automatic retry of unknown Runs.
- New infrastructure or real Provider calls.
- Cross-tenant data inference in the browser.
