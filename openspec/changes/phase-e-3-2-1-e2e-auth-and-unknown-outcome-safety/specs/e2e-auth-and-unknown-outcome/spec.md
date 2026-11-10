# Spec Delta — E2E Authentication & Unknown Outcome Safety

## ADDED Requirements

### Requirement: Authenticated browser E2E

The Playwright suite SHALL exercise the Console through the existing OIDC/AuthGate path using a
test-only token fixture. The fixture SHALL not modify production authentication, log tokens, or commit
credentials.

#### Scenario: App shell loads

- **GIVEN** a real Keycloak test token and tenant membership
- **WHEN** Playwright opens the Console
- **THEN** the authenticated App shell is displayed
- **AND** Tenant initialization and API requests use the existing app path

#### Scenario: Runs page and detail

- **GIVEN** an authenticated browser session
- **WHEN** Playwright opens `/runs` and a `/runs/:runId` URL
- **THEN** the global Runs list and direct detail/reload are exercised

### Requirement: Complete Unknown Outcome check

Before an Agent execution is allowed, the Console SHALL inspect all pages of failed Runs for that
Agent and tenant for `execution_interrupted_outcome_unknown`.

#### Scenario: FOUND

- **GIVEN** any failed Run page contains the unknown outcome code
- **THEN** the check is FOUND
- **AND** a new execution requires explicit risk confirmation

#### Scenario: NOT_FOUND

- **GIVEN** every failed Run page is clean
- **THEN** the check is NOT_FOUND
- **AND** ordinary execution is allowed

#### Scenario: CHECK_INCOMPLETE

- **GIVEN** a page request fails, pagination is invalid, or pages remain
- **THEN** the check is CHECK_INCOMPLETE
- **AND** execution is blocked with a fail-closed explanation

#### Scenario: non-unknown failures

- **GIVEN** Runs have ordinary failure or before-dispatch codes
- **THEN** they are not classified as unknown outcome

### Requirement: Risk confirmation and idempotency

On FOUND, cancellation SHALL send no execution request. Confirmation SHALL initiate exactly one
explicit new execution with a fresh Idempotency-Key. No automatic retry or Run creation is allowed.

#### Scenario: Cancel

- **WHEN** the operator cancels the unknown-outcome confirmation
- **THEN** no execute API request is sent

#### Scenario: Confirm

- **WHEN** the operator confirms
- **THEN** one execute request is sent with an Idempotency-Key

### Requirement: Check scope isolation

The check SHALL be keyed by tenant and Agent and SHALL not reuse a completed check for a different
tenant or Agent.

#### Scenario: Context changes

- **GIVEN** a check is in progress or complete for tenant/Agent A
- **WHEN** the tenant or Agent changes
- **THEN** only the new context's check can govern execution
