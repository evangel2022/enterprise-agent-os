# Tasks — Phase E.3-1 Tenant-scoped Global Runs API

## 1. API and Repository

- [x] 1.1 Extend `ExecutionRunRepository.list_page` with optional `agent_id` and `status` filters while
      retaining mandatory `tenant_id`, stable `created_at DESC, id DESC` ordering, and existing cursor
      semantics.
- [x] 1.2 Add `GET /api/v1/runs` with `agent_id`, `status`, `page_size` (1–100), and cursor query
      parameters using `agent:read`.
- [x] 1.3 Add `GET /api/v1/runs/{run_id}` using tenant-scoped `get_by_id` and non-leaking 404.
- [x] 1.4 Register the new `/runs` router without changing existing Agent execution routes.
- [x] 1.5 Reuse `ExecutionRunResponse`, `ExecutionRunListData`, and the existing cursor codec.

## 2. Tests

- [x] 2.1 Add real PostgreSQL/HTTP coverage for multi-Agent list, Agent filter, status filter, combined
      filter, cursor pagination, duplicate-free pages, page-size boundaries, invalid cursor, detail,
      missing/foreign 404, and no-read 403.
- [x] 2.2 Run the new tests against the real PostgreSQL-backed API. Evidence: 4 passed.
- [x] 2.3 Run existing execution reliability API, Agent API, RBAC, and tenancy tests. Evidence:
      58 passed, 1 skipped in the combined selected run before the no-read token was supplied; the
      final global test run passed all 4 including no-read 403.
- [x] 2.4 Run full backend pytest, Ruff, and compile. Evidence: 297 passed, 31 skipped; Ruff PASS;
      Compile PASS.

## 3. Documentation and Constraints

- [x] 3.1 Create this OpenSpec change without including Console UI or retry scope.
- [x] 3.2 Confirm no migration or new infrastructure is required.
- [x] 3.3 Record actual test results and unresolved verification limits.
