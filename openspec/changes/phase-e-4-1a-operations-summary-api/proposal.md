# Proposal — Phase E.4-1A Tenant-scoped Operations Summary API

**Change ID:** `phase-e-4-1a-operations-summary-api`

## Why

The E.4-0 assessment established that the Console cannot produce accurate tenant-wide Agent/Run KPIs
without unbounded client page traversal. The existing list APIs have no date range or aggregate.

## What Changes

- Add `GET /api/v1/operations/summary?window=7d|30d`.
- Return current Agent counts by status and database-computed Run aggregates for the selected UTC
  window.
- Return exact unknown-outcome and before-dispatch counts, terminal success/failure rates, and UTC
  daily trend buckets.
- Use existing `agent:read`, TenantContext, UoW, and RLS.
- No migration, no Approval/Audit, no Console UI, no P50/P95, no provider/model grouping, no new
  infrastructure.

## Impact

Adds one backend route/service/repository/schema and tests. Existing APIs and E.3 behavior are
unchanged.
