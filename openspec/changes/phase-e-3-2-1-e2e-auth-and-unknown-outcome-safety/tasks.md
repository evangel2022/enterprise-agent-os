# Tasks — Phase E.3-2.1 E2E Authentication & Unknown Outcome Safety

## 1. E2E Authentication

- [x] 1.1 Add test-only Keycloak Direct Grant/OIDC storage fixture.
- [x] 1.2 Inject the token through the existing OIDC user storage path; do not modify production auth.
- [x] 1.3 Keep tokens in memory and out of logs/files/repository.
- [x] 1.4 Update existing Playwright specs to use the authenticated fixture and current app/data.
- [x] 1.5 Add authenticated Runs/detail/unknown E2E coverage.

## 2. Full Unknown Outcome Check

- [x] 2.1 Add tenant/Agent-keyed paginated check over failed Runs using the existing API/cursor.
- [x] 2.2 Classify FOUND / NOT_FOUND / CHECK_INCOMPLETE; only NOT_FOUND after all pages.
- [x] 2.3 Treat ordinary failed and before-dispatch as non-unknown.
- [x] 2.4 Block execute on CHECKING/CHECK_INCOMPLETE; require confirmation on FOUND.
- [x] 2.5 Ensure cancel sends no execute and confirm sends one request with a fresh key.

## 3. Verification

- [x] 3.1 Vitest: 76 passed across 17 files.
- [x] 3.2 Playwright: 9 passed (6 updated Console + 2 Unknown safety + 1 screenshot capture).
- [x] 3.3 Typecheck / Lint / Build pass.
- [x] 3.4 Create and strictly validate this OpenSpec change.

## Evidence Notes

- Playwright authentication is a real Keycloak test token; Unknown history/execute responses are
  route-mocked in the two safety tests to avoid paid Provider calls and to create a deterministic
  unknown historical outcome.
- No backend API, migration, RLS, Tenant Membership, Recovery Worker or production auth file changed.
