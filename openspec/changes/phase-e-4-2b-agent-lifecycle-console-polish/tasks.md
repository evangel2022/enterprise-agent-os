# Tasks — Phase E.4-2B Agent Lifecycle Console Polish

## 1. Copy and capabilities

- [x] 1.1 Remove read-only/not-implemented/deferred claims for implemented Registry and Detail features.
- [x] 1.2 Align Availability and Record Identity with real lifecycle/runtime/execution support.
- [x] 1.3 Keep Approval, advanced Policy binding, and Compliance audit explicitly Deferred.
- [x] 1.4 Rename Agent Events to Lifecycle Evidence and disclaim compliance audit.

## 2. Permission experience

- [x] 2.1 Add role-to-permission projection mirroring backend RBAC.
- [x] 2.2 Hide Create when `agent:create` is absent.
- [x] 2.3 Hide Edit/Activate/Disable/Archive/Restore/Execute without matching permission.
- [x] 2.4 Disable lifecycle-events fetch and hide the tab without `audit:read`.
- [x] 2.5 Keep backend 403 as final authorization boundary.

## 3. Evidence and filtering

- [x] 3.1 Show Created By, Updated By, and conditional Archived By.
- [x] 3.2 Label Actor User ID and Request ID without inventing user names.
- [x] 3.3 Send server-side status, risk, and Agent type filters.
- [x] 3.4 Include tenant + all filters in query keys; reset cursor on filter change.
- [x] 3.5 Preserve filters for Load More using the same infinite-query closure.
- [x] 3.6 Keep search as a client-side refinement only.

## 4. Demo content and verification

- [x] 4.1 Provide Supplier Risk Review Agent example without inserting data.
- [x] 4.2 Add permission, copy, evidence, and filter tests.
- [x] 4.3 Run Vitest, Playwright, typecheck, lint, build.
- [x] 4.4 Strict OpenSpec validation.

## Evidence

- `permissions.test.ts`: role projection.
- `agents-page.test.tsx`: viewer/operator controls, evidence fields, type filter.
- Existing API client test covers status/risk/type query parameters.
- No backend or database changes.
