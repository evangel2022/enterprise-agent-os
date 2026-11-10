# Proposal — Phase E.3-2.2 Fresh Execution Preflight Check

**Change ID:** `phase-e-3-2-2-fresh-execution-preflight-check`

## Why

The E.3-2.1 Unknown Outcome check used a 30-second React Query cache. A cached NOT_FOUND could permit
a new execution even if a newer failed Run was already an unknown Provider outcome.

## What Changes

- Add a network-only fresh preflight function that pages through all failed Runs for the current
  Agent/tenant on every explicit Execute operation.
- Execute calls the fresh function directly; it does not read the React Query cache.
- The preflight returns FOUND / NOT_FOUND / CHECK_INCOMPLETE. NOT_FOUND is returned only after all
  pages complete successfully.
- Block execute while checking or incomplete; require explicit confirmation for FOUND.
- Abort the in-flight preflight when the component unmounts or the tenant/Agent context changes.
  Context-keyed remount prevents old checks from authorizing a new context.
- Generate the new Idempotency-Key once at the explicit click, before preflight; confirmation reuses
  that key, while a new explicit operation gets a new key.
- Add tests for stale cached FOUND/NOT_FOUND bypass, page failures, cursor anomalies, duplicate
  clicks, cancellation, confirmation, and abort.

## Non-Goals

- Backend API, database, migration, RLS, Tenant Membership, Recovery Worker, or E.2 changes.
- Automatic retry, automatic Run creation, Provider calls, or retry framework.
- New infrastructure.
