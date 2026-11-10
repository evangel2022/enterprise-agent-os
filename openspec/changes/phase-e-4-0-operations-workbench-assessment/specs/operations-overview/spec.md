# Spec Delta — Agent Operations Overview

## ADDED Requirements

### Requirement: Metrics are traceable

Every Operations KPI or chart SHALL be traceable to an existing documented API field and an explicit
calculation. Unsupported metrics SHALL be unavailable, not fabricated.

#### Scenario: Unsupported approval metric

- **GIVEN** no Approval model/API exists
- **WHEN** the Operations Overview is rendered
- **THEN** no Pending Approval count is shown as zero or simulated data

### Requirement: Tenant-wide totals

Tenant KPI totals SHALL NOT be computed solely from the first page of a paginated API.

#### Scenario: Paginated inventory

- **GIVEN** the tenant has more items than one page
- **WHEN** totals are displayed
- **THEN** the calculation uses a complete server aggregate or all pages with an explicit limitation

### Requirement: Execution outcome semantics

Unknown Outcome and before-dispatch interruption SHALL be presented separately from ordinary failure.

#### Scenario: Unknown outcome

- **GIVEN** a failed Run has `execution_interrupted_outcome_unknown`
- **THEN** it is counted in the Unknown Outcome metric
- **AND** it is not labeled an ordinary failed result

#### Scenario: Success rate

- **GIVEN** terminal Runs exist
- **THEN** success rate is computed from `succeeded / (succeeded + failed)`
- **AND** queued/running are excluded
- **AND** unknown is disclosed as part of the failed denominator

### Requirement: Time range and tenant scope

Historical metrics SHALL use a declared time range and the existing tenant context/RLS.

#### Scenario: Tenant switch

- **GIVEN** a summary for tenant A
- **WHEN** the selected tenant changes
- **THEN** tenant A's cached summary is not displayed for tenant B
- **AND** the query key and request use tenant B

### Requirement: No fabricated governance data

Approvals and compliance Audit SHALL remain unavailable until their domain APIs exist. Agent lifecycle
events SHALL NOT be presented as a compliance audit trail.

#### Scenario: Missing audit API

- **GIVEN** no compliance Audit API or model exists
- **WHEN** the Operations Overview is rendered
- **THEN** no audit count or audit timeline is presented as live data
- **AND** Agent lifecycle events are labeled as lifecycle activity, not compliance audit evidence
