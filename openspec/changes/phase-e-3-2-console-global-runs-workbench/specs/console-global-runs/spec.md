# Spec Delta — Console Global Runs Workbench

## ADDED Requirements

### Requirement: Global Runs listing

The Console SHALL load `/runs` from the tenant-scoped global Runs API and SHALL NOT compose the list
from per-Agent Run requests.

#### Scenario: Tenant-scoped list

- **GIVEN** the selected tenant has Runs for more than one Agent
- **WHEN** the operator opens `/runs`
- **THEN** the page requests `/api/v1/runs`
- **AND** displays only Runs returned for that tenant

#### Scenario: Filter and pagination integrity

- **GIVEN** the operator has loaded a page using filters
- **WHEN** the Agent or status filter changes
- **THEN** the cursor is reset
- **AND** a cursor from a different filter set is never reused

#### Scenario: Tenant cache isolation

- **GIVEN** Runs are displayed for tenant A
- **WHEN** the selected tenant changes to tenant B
- **THEN** tenant A's Runs are not displayed
- **AND** the Runs request uses tenant B's request context

### Requirement: Idempotent execution requests

Every explicit Console execution operation SHALL generate a UUID idempotency key and send it as
`Idempotency-Key`. A retry of the same logical operation SHALL reuse that key; a later explicit
operation SHALL create a new key. The key SHALL not be displayed or logged.

#### Scenario: First execution

- **GIVEN** the operator explicitly starts an execution
- **WHEN** the request is sent
- **THEN** an `Idempotency-Key` header is present

#### Scenario: Repeated explicit execution

- **GIVEN** a completed execution operation
- **WHEN** the operator explicitly starts another execution
- **THEN** a new idempotency key is used

### Requirement: Run detail

The Console SHALL provide a directly addressable `/runs/:runId` route backed by
`GET /api/v1/runs/{run_id}`.

#### Scenario: Direct refresh

- **WHEN** the operator opens or refreshes `/runs/:runId`
- **THEN** the Run is loaded from the API for the current tenant
- **AND** loading and error states are shown

### Requirement: Unknown execution outcome

A Run whose `error.code` is `execution_interrupted_outcome_unknown` SHALL be presented as an explicit
warning, not ordinary failure. The Console SHALL NOT automatically retry or create a replacement Run.
When prior loaded Runs contain that outcome, a new Agent execution SHALL require explicit risk
confirmation; cancellation SHALL not send a request.

#### Scenario: Unknown outcome detail

- **GIVEN** a Run has `execution_interrupted_outcome_unknown`
- **WHEN** its detail is displayed
- **THEN** the warning explains that the Provider outcome cannot be confirmed
- **AND** no automatic retry control is shown

#### Scenario: Confirmation canceled

- **GIVEN** a prior loaded Run has unknown outcome
- **WHEN** the operator starts an Agent execution and cancels the confirmation
- **THEN** no execution API request is sent

### Requirement: Existing authorization semantics

Global Runs reads SHALL use the existing backend `agent:read` permission. The Console SHALL display
403 errors through the existing API error presentation and SHALL NOT infer permissions from role names.

#### Scenario: Forbidden global Runs request

- **GIVEN** the backend denies a Runs request with HTTP 403
- **WHEN** the Console renders the failure
- **THEN** it shows a permission-aware error state using the API error
- **AND** it does not derive a different permission from the user's role name
