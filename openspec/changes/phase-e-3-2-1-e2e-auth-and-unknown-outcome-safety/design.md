# Design — Phase E.3-2.1 E2E Authentication & Unknown Outcome Safety

## 1. E2E authentication fixture

The existing Console uses `react-oidc-context` with `oidc-client-ts` and sessionStorage user storage.
The E2E fixture:

- obtains a real access token from the Keycloak test realm using the existing test-only Direct Grant
  client, or accepts `PLAYWRIGHT_AUTH_TOKEN`;
- decodes standard claims and builds the same OIDC user storage shape used by the production AuthGate;
- supplies it to a Playwright browser context with `addInitScript` before app scripts run;
- keeps the token only in memory; it does not write a storageState file, log the token, or modify
  production authentication.

Each test gets a fresh context/token. The app still invokes AuthGate, TenantProvider, real API calls,
and real `agent:read`/`agent:execute` checks. This is a **real-OIDC test token fixture**, not a
production auth bypass.

Dedicated Unknown Outcome E2E tests intercept the failed-history list and execute response to avoid
real Provider calls; all other E2E flows use the real API. Those tests are explicitly mocked-data for
the unknowable historical Provider outcome.

## 2. Full pagination check

`useUnknownOutcomeCheck(agentId)` is an infinite query:

```text
GET /api/v1/runs?agent_id=<id>&status=failed&page_size=100
GET /api/v1/runs?agent_id=<id>&status=failed&page_size=100&cursor=<next_cursor>
```

It follows `has_more`/`next_cursor` until the final page or until an unknown error code is found. Query
keys include tenant and Agent. The check is classified:

```text
FOUND            any failed Run has execution_interrupted_outcome_unknown
NOT_FOUND        all pages loaded, no unknown code
CHECK_INCOMPLETE network/API error, pending page traversal, or has_more without next_cursor
```

Ordinary failed Runs and `execution_interrupted_before_dispatch` do not become FOUND.

Agent execution behavior:

- CHECKING: do not send execute; show a retry-later message.
- FOUND: open the explicit risk confirmation; cancel sends nothing; confirm sends one execution with a
  fresh Idempotency-Key.
- NOT_FOUND: allow normal execution.
- CHECK_INCOMPLETE: block execute and display the fail-closed warning. No ordinary one-click bypass.

No automatic retry, automatic Run creation, status mutation, or Provider call is performed by the
check.

## 3. Scope

No backend changes. The API response already includes `error.code`. The existing list/cursor contract
and API Client are reused.
