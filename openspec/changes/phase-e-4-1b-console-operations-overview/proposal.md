# Proposal — Phase E.4-1B Console Operations Overview

**Change ID:** `phase-e-4-1b-console-operations-overview`

## Why

E.4-1A added an accurate tenant-scoped Operations summary API, but the Console Overview is still an
Agent-inventory page that counts only loaded pages and does not expose Run health or operational risk.

## What Changes

- Add a typed Operations summary API client method and tenant/window-aware query hook.
- Replace the Overview with an Agent Operations dashboard:
  - six primary KPI cards;
  - secondary queued/running/before-dispatch and Agent-state indicators;
  - server-computed daily execution trend;
  - count-only operational attention;
  - latest Runs from the existing Global Runs API;
  - quick links to existing Agent Registry and Global Runs.
- Add real 7d/30d switching, refresh, loading, error, empty, and tenant-isolation behavior.
- Add Vitest unit/component tests and Playwright dashboard tests using the real authenticated API.

## Non-Goals

- Backend, database, migration, config, or authentication changes.
- Approval/Audit implementation or fake counts.
- Exact Unknown Outcome queue or Run filtering.
- P50/P95 latency.
- Provider/model analytics.
- Unified activity timeline.
