# Tasks — Phase E.4-0 Operations Workbench Assessment

## 1. Assessment

- [x] 1.1 Read Git/OpenSpec/workspace baseline.
- [x] 1.2 Inventory Agent, ExecutionRun, AgentEvent, Approval, Audit models/APIs.
- [x] 1.3 Inventory Console pages, reusable components, tenant query keys and states.
- [x] 1.4 Produce metrics data dictionary with real sources and limitations.
- [x] 1.5 Compare frontend-only, minimal summary API, and staged options.
- [x] 1.6 Produce E.4-1 page design, gaps, risks and acceptance criteria.

## 2. E.4-1 Future Work (not implemented)

- [ ] 2.1 Add tenant-scoped `GET /api/v1/operations/summary` with `window=7d|30d`, `agent:read`,
      RLS/UoW, aggregate counts/rates/error codes/latency/trend.
- [ ] 2.2 Add response schema with denominator, sample size, generated_at and explicit unavailable fields.
- [ ] 2.3 Add real PostgreSQL aggregate/RBAC/tenant-boundary tests.
- [ ] 2.4 Build Console Operations Overview with time range, KPI cards, trend and attention queue.
- [ ] 2.5 Use existing `/runs` and `/agents` for drill-down; no fake Approval/Audit values.
- [ ] 2.6 Preserve tenant query keys, loading/error/empty states, and no first-page totals.
