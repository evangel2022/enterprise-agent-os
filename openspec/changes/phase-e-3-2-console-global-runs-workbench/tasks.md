# Tasks — Phase E.3-2 Console Global Runs Workbench & Idempotent Execution

## 1. API Client & Idempotency

- [x] 1.1 Add optional `idempotencyKey` to typed `executeAgent` options while preserving existing
      call signatures.
- [x] 1.2 Send `Idempotency-Key` only when supplied; preserve auth and tenant headers.
- [x] 1.3 Add global `listRuns` and `getRun` client methods using `/api/v1/runs`.
- [x] 1.4 Generate keys at explicit user action time; pass them through mutation variables; never log
      or render keys.
- [x] 1.5 Add API Client tests for key/no-key compatibility and global runs endpoints.

## 2. Global Runs Workbench

- [x] 2.1 Replace per-Agent composition with `/api/v1/runs` list query.
- [x] 2.2 Add Agent and status filters, resetting cursor/history on filter changes.
- [x] 2.3 Add previous/next cursor navigation with no cursor mixing.
- [x] 2.4 Add loading, empty, and error states; include tenant in all query keys.
- [x] 2.5 Add tenant-scoped remount/reset so a tenant switch cannot display previous tenant cache.

## 3. Run Detail & Outcome UX

- [x] 3.1 Add `/runs/:runId` direct-link route and `getRun` query.
- [x] 3.2 Reuse the Run detail presentation for Agent history and global detail.
- [x] 3.3 Show before-dispatch and unknown-outcome warnings; never show unknown as ordinary failure.
- [x] 3.4 Gate new Agent execution after a loaded unknown outcome behind explicit confirmation.
- [x] 3.5 Cancel the confirmation without sending an API request.

## 4. Verification

- [x] 4.1 Add Vitest coverage for API headers, global list/filter/cursor, detail direct route, unknown
      warning, and risk confirmation.
- [x] 4.2 Run Console Vitest; record actual result. Evidence: 67 passed across 16 files after the
      final test additions.
- [x] 4.3 Run Console Playwright; record actual result or environment block. Evidence: test runner and
      system Chrome launched; the E2E authentication fixture is implemented in E.3-2.1, with final
      results recorded there.
- [x] 4.4 Run Console typecheck and production build. Evidence: both PASS.
- [x] 4.5 Create and strictly validate this OpenSpec change.
