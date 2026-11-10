# Spec Delta — Agent Operations Overview

## ADDED Requirements

### Requirement: Real summary-backed KPIs

The Overview SHALL display Agent and Run KPIs from the Operations summary API, never by aggregating
Agent or Run list pages in the browser.

#### Scenario: Server data

- **GIVEN** the summary API returns Agent, Run and trend data
- **THEN** the page displays those exact values
- **AND** does not call the Agent/Run list APIs to calculate KPIs

#### Scenario: Unavailable rate

- **GIVEN** `success_rate` is null
- **THEN** the page shows an unavailable marker (`—`), not 0%

### Requirement: Time window

The page SHALL offer 7-day and 30-day Run windows; Agent counts remain current state.

#### Scenario: Window switch

- **WHEN** the user selects 30 Days
- **THEN** the page requests the summary with `window=30d`
- **AND** KPI and trend update from the new response

### Requirement: Unknown outcome semantics

Unknown Outcome SHALL be prominent and separate from ordinary failure while remaining part of the
Failed count.

#### Scenario: Unknown outcome exists

- **GIVEN** a failed Run has `execution_interrupted_outcome_unknown`
- **THEN** Unknown Outcome has its own KPI and attention item
- **AND** Failed Runs still includes it
- **AND** Before Dispatch Interrupted is shown separately

### Requirement: Server trend

The execution trend SHALL use the summary `trend` array, preserving zero buckets and displaying exact
daily values.

#### Scenario: Zero bucket

- **GIVEN** a day has no Runs
- **THEN** the chart displays a zero-value bucket

### Requirement: Tenant isolation

Summary and recent-Runs query keys SHALL include Tenant ID.

#### Scenario: Tenant switch

- **GIVEN** tenant A's KPI is visible
- **WHEN** the selected tenant becomes B
- **THEN** A's KPI is no longer displayed while B loads
- **AND** B's response is rendered only for B

### Requirement: Honest operational attention

The attention section SHALL use summary counts only. It SHALL NOT fabricate exception records or claim
an exact Unknown Outcome queue exists.

#### Scenario: Attention link

- **GIVEN** the summary reports failed or queued Runs
- **WHEN** the operator opens the attention section
- **THEN** the operator is directed to the existing Global Runs page
- **AND** the copy explains that only aggregate counts are available

### Requirement: Scope honesty

Approvals, compliance Audit and latency percentiles SHALL NOT be displayed while their backends are
unavailable or out of scope.

#### Scenario: No approval API

- **GIVEN** no Approval API exists
- **WHEN** the Operations Overview is rendered
- **THEN** no Pending Approvals KPI or fake approval rows appear
