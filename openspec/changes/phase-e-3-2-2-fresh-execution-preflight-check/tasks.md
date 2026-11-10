# Tasks — Phase E.3-2.2 Fresh Execution Preflight Check

## 1. Fresh preflight

- [x] 1.1 Add network-only paginated `fetchFreshUnknownOutcomeCheck`.
- [x] 1.2 Page through all failed Runs; not_found only after complete success.
- [x] 1.3 Detect FOUND / NOT_FOUND / INCOMPLETE and invalid cursor.
- [x] 1.4 Abort signal checked before every page; context changes abort the old check.

## 2. Execution gate

- [x] 2.1 Use the fresh function on every explicit Execute action; never use cached status.
- [x] 2.2 Prevent duplicate checks/execute requests with an in-flight guard and disabled button.
- [x] 2.3 Block execute on CHECKING/INCOMPLETE with explicit messages.
- [x] 2.4 FOUND confirmation reuses the operation's key; cancel sends no execute.
- [x] 2.5 New explicit operation creates a new key.
- [x] 2.6 Key content is not rendered or logged.

## 3. Tests and validation

- [x] 3.1 Vitest: 87 passed across 18 files.
- [x] 3.2 Playwright: 9 passed.
- [x] 3.3 Typecheck / Lint / Build pass.
- [x] 3.4 Create and strictly validate this OpenSpec change.

## Evidence

- `preflight.test.ts`: 9 tests.
- `agent-execution-idempotency.test.tsx`: 6 tests including stale cache bypass and duplicate click.
- `queries.test.ts` retains pagination classification coverage.
- E2E unknown tests route-mock failed history/execute to avoid Provider calls; all other E2E auth and API
  interactions are real.
