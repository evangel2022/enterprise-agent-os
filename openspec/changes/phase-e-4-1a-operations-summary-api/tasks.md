# Tasks — Phase E.4-1A Tenant-scoped Operations Summary API

## 1. Implementation

- [x] 1.1 Add Operations repository with database-side Agent and Run aggregates.
- [x] 1.2 Add OperationsSummaryService with UTC window boundaries, rates, and empty-day trend fill.
- [x] 1.3 Add Operations schemas and `/operations/summary` route with `agent:read`.
- [x] 1.4 Register route in the protected API router.
- [x] 1.5 Keep all queries tenant-scoped and within the existing UoW/RLS session.

## 2. Verification

- [x] 2.1 Real PostgreSQL/API test: 7d/30d, statuses, unknown/before/other, rates, trend reconciliation.
- [x] 2.2 Real PostgreSQL test: empty tenant and zero terminal denominator.
- [x] 2.3 API tests: authorized, missing auth, no-read/unprovisioned, missing tenant, invalid window.
- [x] 2.4 Existing backend regression: 297 passed, 33 skipped.
- [x] 2.5 Ruff and compile pass.
- [x] 2.6 Strict OpenSpec validation.

## Constraints

- No migration, index, Console, Approval/Audit, P50/P95, provider/model grouping, or new infrastructure.
