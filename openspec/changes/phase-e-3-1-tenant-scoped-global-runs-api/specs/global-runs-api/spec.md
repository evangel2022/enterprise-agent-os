# Spec Delta — Tenant-scoped Global Runs API

## ADDED Requirements

### Requirement: Global Run listing is tenant-scoped

The API SHALL list execution runs for the current verified tenant only. An optional `agent_id` and
`status` SHALL filter records before pagination. The result SHALL be ordered by `created_at DESC,
id DESC` and SHALL use the existing keyset cursor format.

#### Scenario: Multiple Agents in one tenant

- **GIVEN** the current tenant has Runs for more than one Agent
- **WHEN** the caller requests `GET /api/v1/runs` without `agent_id`
- **THEN** the response contains only Runs belonging to that tenant
- **AND** Runs from different Agents may be present

#### Scenario: Agent and status filters

- **GIVEN** a tenant with Runs in several states
- **WHEN** the caller supplies `agent_id` and/or `status`
- **THEN** only matching Runs are returned
- **AND** pagination is evaluated after filtering

#### Scenario: Stable pagination

- **GIVEN** more Runs than the requested `page_size`
- **WHEN** the caller follows `next_cursor`
- **THEN** the next page contains no duplicate Run IDs
- **AND** no Run that satisfies the filters is skipped by unstable ordering

### Requirement: Run details are tenant-safe

The API SHALL return a single Run only when it belongs to the current tenant.

#### Scenario: Existing tenant Run

- **GIVEN** a Run belongs to the current tenant
- **WHEN** the caller requests `GET /api/v1/runs/{run_id}`
- **THEN** the complete existing ExecutionRun response is returned

#### Scenario: Missing or foreign Run

- **GIVEN** a Run does not exist or belongs to another tenant
- **WHEN** the caller requests `GET /api/v1/runs/{run_id}`
- **THEN** the API returns the same 404 `run_not_found` response
- **AND** no other-tenant content is returned

### Requirement: Existing authorization is required

Both endpoints SHALL require the existing `agent:read` permission and the existing tenant context.

#### Scenario: No read permission

- **GIVEN** an authenticated principal without tenant access or `agent:read`
- **WHEN** the principal calls either Runs endpoint
- **THEN** the API returns 403
- **AND** no Run data is returned

### Requirement: Query validation

`page_size` SHALL be between 1 and 100. Invalid cursors SHALL use the project's existing invalid-cursor
400 response. Invalid status values SHALL be rejected by request validation.

#### Scenario: Invalid page size or cursor

- **GIVEN** `page_size=0`, `page_size=101`, or an invalid cursor
- **WHEN** the caller requests the global Run list
- **THEN** the API returns the appropriate validation/cursor error
- **AND** no unfiltered result is returned
