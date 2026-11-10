# Spec Delta — Investor Demo Freeze

## ADDED Requirements

### Requirement: Repeatable lifecycle demo

The repository SHALL contain an authenticated browser regression that creates a unique Agent, verifies
Draft/Revision 1, Activate/Active/Revision 2, Disable/Disabled/Revision 3, Reactivate/Active/Revision 4,
executes the deterministic runtime, and verifies the same Run in Agent Detail and Global Runs.

#### Scenario: Full lifecycle

- **GIVEN** an Owner test session
- **WHEN** the lifecycle regression runs
- **THEN** every transition and revision is verified against the real API
- **AND** the execution Run is opened in Run detail

### Requirement: Unknown Outcome safety boundary

The safety regression SHALL prove that opening the risk dialog and canceling send no execute request,
and only explicit confirmation sends one request. It SHALL document any route-mock boundary.

#### Scenario: Cancel

- **GIVEN** a failed-history response indicating Unknown Outcome
- **WHEN** the operator opens and cancels the confirmation
- **THEN** no execute request is sent
- **AND** no automatic retry occurs

### Requirement: Frozen demo data and package

The package SHALL document the approved tenant, Agent, Run, events, risk examples, screenshots,
deterministic runtime, and startup commands without credentials.

#### Scenario: Operator handoff

- **GIVEN** a new operator reads `docs/investor-demo/`
- **THEN** they can identify the frozen IDs, start the environment, and run the script
- **AND** they understand that deterministic runtime is not external LLM inference

### Requirement: Measurement boundary

Provider latency and UI duration SHALL be documented as different measurements.

#### Scenario: Zero provider latency

- **GIVEN** a sub-millisecond deterministic execution
- **THEN** API `latency_ms` may be zero
- **AND** the UI may display a non-zero timestamp delta
- **AND** neither is fabricated
