# Spec Delta — Fresh Execution Preflight Check

## ADDED Requirements

### Requirement: Every explicit execution performs a fresh check

Each user-initiated Execute action SHALL perform a network request for the current Agent and tenant's
failed Runs, independent of any React Query cache. The check SHALL follow all cursor pages.

#### Scenario: Cached result is bypassed

- **GIVEN** the query cache contains a previous FOUND or NOT_FOUND result
- **WHEN** the user clicks Execute
- **THEN** a new failed-Runs request is sent

#### Scenario: Complete check required for NOT_FOUND

- **GIVEN** all failed-Run pages load successfully
- **WHEN** no page contains `execution_interrupted_outcome_unknown`
- **THEN** the result is NOT_FOUND
- **AND** execution may proceed

#### Scenario: Page failure

- **GIVEN** any failed-Run page request or cursor validation fails
- **THEN** the result is CHECK_INCOMPLETE
- **AND** no execute request is sent

### Requirement: Context isolation and cancellation

An in-flight check SHALL be aborted when the Agent or tenant context changes or the component unmounts.
An old result SHALL NOT authorize execution in a new context.

#### Scenario: Context switch

- **GIVEN** a check is in flight for Agent/tenant A
- **WHEN** the user changes Agent or tenant
- **THEN** the check is aborted
- **AND** its result cannot trigger execution

### Requirement: Single explicit execution

The UI SHALL prevent duplicate checks and execute requests from repeated clicks. FOUND SHALL require
confirmation; cancel SHALL send no execute; confirm SHALL send one execute with the operation's fresh
Idempotency-Key. A new explicit operation SHALL use a new key.

#### Scenario: Cancel

- **WHEN** the user cancels the FOUND confirmation
- **THEN** no execute request is sent

#### Scenario: Confirm

- **WHEN** the user confirms
- **THEN** one execute request is sent
- **AND** it contains the operation's Idempotency-Key
