# Proposal — Phase E.3-2.1 E2E Authentication & Unknown Outcome Safety

**Change ID:** `phase-e-3-2-1-e2e-auth-and-unknown-outcome-safety`

## Why

E.3-2 left two safety/verification gaps:

1. Playwright could not reach the authenticated Console because no browser OIDC session fixture
   existed; the app stopped at the login page.
2. Agent Detail checked only the loaded 50-Run page for
   `execution_interrupted_outcome_unknown`, which could allow a new execution when an older
   unknown-outcome Run existed.

## What Changes

- Add an E2E-only authentication fixture that obtains a real Keycloak test token via Direct Grant and
  injects the existing oidc-client storage shape into the browser session. Production auth code is not
  changed.
- Update the Playwright context fixture to use that token in memory; no token file, log, or repository
  credential is created.
- Add full-pagination Unknown Outcome checking for one Agent using
  `GET /api/v1/runs?agent_id=...&status=failed` and the existing cursor.
- Classify the check as FOUND / NOT_FOUND / CHECK_INCOMPLETE; execution is blocked unless the check
  completes, and FOUND requires explicit confirmation.
- Add Vitest and Playwright coverage for auth shell, Runs filters/detail, unknown outcome warning,
  confirmation/cancel, check failure, and pagination behavior.

## Non-Goals

- Backend/API, database, migration, RLS, Tenant Membership, Recovery Worker, or E.2 changes.
- Real Provider calls; unknown-history and execute responses are route-mocked in the dedicated E2E
  safety tests.
- Automatic retry or automatic replacement Runs.
- Production authentication bypass or a production mock-auth switch.
