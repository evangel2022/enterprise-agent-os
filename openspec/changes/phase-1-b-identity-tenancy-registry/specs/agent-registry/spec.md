# Spec Delta — Agent Registry

## Purpose

Provide durable, tenant-scoped Agent metadata management through authenticated APIs and the Console,
without implying Agent execution or retaining the read-only seed projection.

## ADDED Requirements

### Requirement: Agents are persistent tenant-owned records

The system SHALL persist Agents in PostgreSQL. Every Agent SHALL belong to exactly one verified tenant
and SHALL store a UUID ID, tenant ID, slug, name, description, agent type, lifecycle status, risk level,
validated configuration, creator, revision, and timestamps.

#### Scenario: Created Agent is persisted

- **GIVEN** an authorized user in tenant A
- **WHEN** they create an Agent
- **THEN** the Agent is stored in PostgreSQL under tenant A
- **AND** it remains available after an API restart
- **AND** it is not sourced from a seed manifest

#### Scenario: Tenant ownership is server-derived

- **GIVEN** an authenticated user in tenant A
- **WHEN** they create an Agent without supplying a tenant
- **THEN** the Agent is owned by tenant A
- **AND** the caller's local user identity is recorded as creator

### Requirement: Tenant slugs are unique

Within a tenant, Agent slug SHALL be unique and immutable after creation. Agent IDs SHALL be UUIDs.

#### Scenario: Duplicate slug

- **GIVEN** an Agent already uses a slug in tenant A
- **WHEN** another Agent is created in tenant A with that slug
- **THEN** the API returns a conflict error
- **AND** no second record is written

#### Scenario: Same slug in different tenants

- **GIVEN** tenant A and tenant B are both verified separately
- **WHEN** each tenant creates an Agent with the same slug
- **THEN** both records are allowed

#### Scenario: Slug change attempt

- **GIVEN** an existing Agent
- **WHEN** an update attempts to change its slug
- **THEN** the API rejects the change

### Requirement: Agent configuration is validated

Agent configuration SHALL be a typed, versioned metadata object. The system SHALL reject unknown fields,
oversized content, malformed tags, and malformed declared-tool entries. Agent configuration SHALL NOT be
executed in Phase 1-B.

#### Scenario: Invalid configuration

- **GIVEN** a create or update request with an unsupported configuration field or malformed tool entry
- **WHEN** the request is submitted
- **THEN** the API returns HTTP 422
- **AND** no record is created or modified

#### Scenario: Declared tools remain metadata

- **GIVEN** an Agent is configured with declared tools
- **WHEN** a user views the Agent
- **THEN** the tools are shown as declarations only
- **AND** no tool invocation or MCP connection is performed

### Requirement: Agent listing supports verified pagination and filtering

The API SHALL provide tenant-scoped Agent listing with bounded pagination, deterministic sorting, text
search, and status/risk/type filters. Counts SHALL be calculated from persisted tenant-scoped data.

#### Scenario: Paged listing

- **GIVEN** tenant A has more Agents than one page
- **WHEN** a caller requests a page
- **THEN** only that page is returned
- **AND** pagination metadata accurately reports page, page size, total, and total pages

#### Scenario: Filtering and search

- **GIVEN** tenant A has Agents with differing names and lifecycle states
- **WHEN** the user applies a supported filter or search term
- **THEN** only matching tenant A records are returned

#### Scenario: Summary reflects persistence

- **GIVEN** persisted Agents exist across tenants
- **WHEN** the Console loads the Overview for tenant A
- **THEN** summary counts reflect only tenant A's persisted Agents

### Requirement: Authorized users can update Agent metadata

Authorized updates SHALL modify permitted metadata/configuration fields only and SHALL record the
updated actor and timestamp.

#### Scenario: Developer edits own Agent

- **GIVEN** a developer created an Agent and the Agent is not archived
- **WHEN** they update permitted metadata or configuration
- **THEN** the update succeeds
- **AND** the creator and tenant ownership remain unchanged

#### Scenario: Unauthorized edit

- **GIVEN** a viewer in tenant A
- **WHEN** they attempt to update an Agent
- **THEN** the API denies the request
- **AND** no data changes

### Requirement: Agent lifecycle transitions are explicit

Agent lifecycle SHALL use `draft`, `active`, `disabled`, and `archived`. New Agents SHALL begin as
`draft`. Only declared transitions SHALL be accepted, and archived Agents SHALL be terminal.

#### Scenario: Activation

- **GIVEN** an admin in tenant A and a draft Agent
- **WHEN** the admin activates it
- **THEN** the Agent status becomes `active`

#### Scenario: Invalid transition

- **GIVEN** an Agent in `archived` state or an undocumented transition is requested
- **WHEN** a status update is submitted
- **THEN** the API returns a conflict error
- **AND** the stored status is unchanged

#### Scenario: Developer cannot publish

- **GIVEN** a developer who created a draft Agent
- **WHEN** they attempt to change its lifecycle status
- **THEN** the API denies the status change
- **AND** the Agent metadata remains editable according to their scope

### Requirement: Agent deletion follows role and lifecycle rules

Hard deletion SHALL require owner/admin authorization and SHALL be limited according to the approved
lifecycle rules. Cross-tenant deletion SHALL be impossible.

#### Scenario: Authorized deletion

- **GIVEN** an owner or admin in tenant A and an eligible Agent
- **WHEN** they delete the Agent
- **THEN** the Agent is removed from tenant A's registry
- **AND** subsequent detail retrieval returns not found

#### Scenario: Cross-tenant deletion

- **GIVEN** an authenticated user with access only to tenant A
- **WHEN** they attempt to delete a tenant B Agent
- **THEN** the API denies the operation without disclosing the Agent
- **AND** the tenant B Agent remains unchanged

#### Scenario: Viewer or developer deletion attempt

- **GIVEN** a viewer or developer in tenant A
- **WHEN** they attempt to delete an Agent
- **THEN** the API denies the request
- **AND** the record remains

### Requirement: Agent errors use the standard API contract

Agent validation, authorization, tenant, conflict, and not-found failures SHALL use the existing
response envelope and appropriate HTTP status codes without exposing protected or cross-tenant data.

#### Scenario: Unknown Agent

- **GIVEN** an authenticated tenant context
- **WHEN** a caller requests an unknown Agent UUID
- **THEN** the API returns the standard structured 404
- **AND** the response does not reveal whether a matching Agent exists in another tenant

#### Scenario: Invalid request

- **GIVEN** an authenticated authorized caller
- **WHEN** an Agent request violates validation or lifecycle rules
- **THEN** the API returns the standard 422 or 409 envelope

### Requirement: Console manages only real registry data

The Console SHALL load Agent lists, summaries, details, create/edit forms, lifecycle controls, and
deletion from the real authenticated API. All seed labels, notices, and read-only Agent limitations
SHALL be removed once the persistent registry is active.

#### Scenario: Console Agent creation

- **GIVEN** an authorized developer, admin, or owner is signed in to a verified tenant
- **WHEN** they complete the Agent creation form
- **THEN** the Agent is created through the API and appears in that tenant's persisted list

#### Scenario: Unauthenticated browser

- **GIVEN** an unauthenticated visitor
- **WHEN** they open an Agent route
- **THEN** the Console sends them to the sign-in flow
- **AND** no Agent data is requested or displayed

#### Scenario: No fabricated counts

- **GIVEN** the registry contains no Agents for a verified tenant
- **WHEN** the Console loads its Agent views
- **THEN** all counts, lists, and summaries reflect the real empty state
- **AND** no seed records or illustrative placeholders are shown

#### Scenario: Seed path removal

- **GIVEN** the persistent registry is enabled
- **WHEN** the API and Console are inspected
- **THEN** no runtime route, component, or service serves the old seed inventory
- **AND** the seed manifest and seed-only response fields are absent

### Requirement: Registry management does not imply runtime execution

Agent CRUD and lifecycle changes SHALL remain registry metadata operations. Phase 1-B SHALL NOT expose
Agent execution, tool execution, multi-agent orchestration, policies, approvals, runs, traces, or audit
evidence.

#### Scenario: Run attempt

- **GIVEN** a persisted Agent
- **WHEN** a user views the Agent in the Console
- **THEN** no functional Run action is available
- **AND** the system does not claim that any Agent is executing
