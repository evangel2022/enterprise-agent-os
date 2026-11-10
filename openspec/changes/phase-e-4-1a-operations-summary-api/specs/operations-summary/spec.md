# Spec Delta — Operations Summary API

## ADDED Requirements

### Requirement: Tenant-scoped summary

The API SHALL return Agent and ExecutionRun aggregates only for the authenticated Tenant, using the
existing TenantContext, UoW, and RLS boundary.

#### Scenario: Foreign tenant data exists

- **GIVEN** another tenant has Agents and Runs
- **WHEN** the current tenant requests the summary
- **THEN** foreign tenant data is excluded
- **AND** all aggregate queries include the current tenant ID

### Requirement: Agent current-state counts

The response SHALL include all current Agent states (`draft`, `active`, `disabled`, `archived`) and a
total, computed by database aggregation.

#### Scenario: Multiple Agents

- **GIVEN** a tenant has Agents in multiple states
- **THEN** each state count and total reflect all Agents in the tenant, not one page

### Requirement: Windowed Run aggregates

Run inclusion SHALL use `window_start <= created_at < window_end` in UTC for `7d` or `30d`.

#### Scenario: Window boundary

- **GIVEN** a Run created before the window start
- **THEN** it is excluded from that window's Run and trend aggregates

### Requirement: Exact failure semantics

Unknown Outcome and before-dispatch interruption SHALL be counted by exact `error.code` and remain
subsets of `failed`.

#### Scenario: Unknown outcome

- **GIVEN** a failed Run has `execution_interrupted_outcome_unknown`
- **THEN** it contributes to `failed` and `unknown_outcome`
- **AND** not to `other_failed`

#### Scenario: Ordinary failure

- **GIVEN** a failed Run has any other error code
- **THEN** it contributes to `failed` and `other_failed`
- **AND** not to `unknown_outcome` or `before_dispatch_interrupted`

### Requirement: Rates

The API SHALL return `terminal_total`, `success_rate`, `failure_rate`, and `rate_denominator`.
Queued/running SHALL be excluded from the denominator. Zero terminal total SHALL return null rates.

#### Scenario: No terminal runs

- **GIVEN** no succeeded or failed Runs in the window
- **THEN** `terminal_total` is zero
- **AND** both rates are null

### Requirement: Daily trend

The API SHALL return UTC daily buckets for the window, including zero days, grouped in the database.
Bucket totals SHALL reconcile with the Run total.

#### Scenario: Reconciliation

- **GIVEN** a summary response
- **WHEN** trend total fields are summed
- **THEN** the sum equals `runs.total`

### Requirement: Authorization and query validation

The endpoint SHALL require `agent:read` and SHALL reject unsupported windows through normal request
validation.

#### Scenario: Unauthorized

- **GIVEN** an authenticated principal without the required tenant/permission
- **THEN** the API returns 403 and no tenant data

#### Scenario: Invalid window

- **WHEN** `window` is not `7d` or `30d`
- **THEN** the API returns the project's standard validation error (422)
