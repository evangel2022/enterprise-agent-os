# Spec Delta — Agent Registry

## Purpose

Provide durable, tenant-scoped Agent metadata management through authenticated APIs and the Console,
without implying Agent execution or retaining the read-only seed projection.

## ADDED Requirements

### Requirement: Agents are persistent tenant-owned records

The system SHALL persist Agents in PostgreSQL. Every Agent SHALL belong to exactly one verified tenant
and SHALL store a UUID ID, tenant ID, slug, name, description, agent type, lifecycle status, risk level,
validated configuration, creator, revision, archive metadata, and timestamps.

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

### Requirement: Tenant slugs are unique and permanently reserved

Within a tenant, Agent slug SHALL be unique and immutable after creation. A slug SHALL remain reserved
after archive or restore and SHALL NOT be reused by a later Agent. Agent IDs SHALL be UUIDs.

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

#### Scenario: Archived slug cannot be reused

- **GIVEN** an Agent with slug `recon` has been archived in tenant A
- **WHEN** a new Agent is created in tenant A with slug `recon`
- **THEN** the API returns a conflict error
- **AND** the original archived record remains associated with the slug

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

The API SHALL provide tenant-scoped Agent listing with bounded keyset pagination, deterministic
sorting, and status/risk/type filters. Counts/summary endpoints are not part of Stage 5.4.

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

#### Scenario: Operator edits an Agent

- **GIVEN** an operator created an Agent and the Agent is not archived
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
`draft`. Only declared transitions SHALL be accepted. Activation SHALL require `agent:activate` and
SHALL NOT be authorized by `agent:update`. Archived Agents MAY be restored only by
Owner/Admin to `draft`; they SHALL NOT be unarchived through a normal status change.

#### Scenario: Activation

- **GIVEN** an admin in tenant A and a draft Agent
- **WHEN** the admin activates it
- **THEN** the Agent status becomes `active`

#### Scenario: Invalid transition

- **GIVEN** an Agent in `archived` state or an undocumented transition is requested
- **WHEN** a status update is submitted
- **THEN** the API returns a conflict error
- **AND** the stored status is unchanged

#### Scenario: Operator cannot publish

- **GIVEN** an operator who created a draft Agent
- **WHEN** they attempt to change its lifecycle status
- **THEN** the API denies the status change
- **AND** the Agent metadata remains editable according to their scope

#### Scenario: Restore an archived Agent

- **GIVEN** an Owner/Admin and an archived Agent in their tenant
- **WHEN** they invoke restore with a valid reason
- **THEN** the Agent becomes `draft`
- **AND** a restore lifecycle event records the actor, time, reason, and request ID
- **AND** the previous archive event remains intact

### Requirement: Archiving is the default deletion behavior

`POST /agents/{agent_id}/archive` SHALL archive an Agent rather than physically delete it. It SHALL require
Owner/Admin authorization, a non-empty reason, with the operation also requiring `If-Match`; it SHALL
record actor, time, reason, request ID, and lifecycle state. Archived records SHALL remain in the
registry and SHALL be the only eligible source for a future physical purge.

#### Scenario: Authorized archive

- **GIVEN** an owner or admin in tenant A and an active Agent
- **WHEN** they invoke the archive route with a valid reason
- **THEN** the Agent becomes archived but remains stored
- **AND** the archive fields identify the actor and time
- **AND** an append-only archive event contains the reason and request ID
- **AND** the Agent can be retrieved as an archived record

#### Scenario: Missing archive reason

- **GIVEN** an authorized administrator
- **WHEN** they attempt archive without a non-empty reason
- **THEN** the API returns HTTP 422
- **AND** the Agent remains unchanged

#### Scenario: Cross-tenant archive or restore

- **GIVEN** an authenticated user with access only to tenant A
- **WHEN** they attempt to archive or restore a tenant B Agent
- **THEN** the API denies the operation without disclosing the Agent
- **AND** the tenant B Agent remains unchanged

#### Scenario: Viewer, operator, or auditor archive attempt

- **GIVEN** a viewer, operator, or auditor in tenant A
- **WHEN** they attempt to archive or restore an Agent
- **THEN** the API denies the request
- **AND** the record remains

#### Scenario: No ordinary physical delete

- **GIVEN** an archived Agent with lifecycle history and future runtime/audit references
- **WHEN** any normal registry API is used
- **THEN** no physical purge is available
- **AND** historical associations cannot be silently removed
- **AND** any future purge is an explicitly approved Owner-only process that preserves tombstone history
  and the permanently reserved slug

### Requirement: Lifecycle actions are recorded append-only

Every Agent archive, restore, and lifecycle transition SHALL append an immutable lifecycle record with
tenant, Agent, action, prior/resulting state, actor, timestamp, reason where required, and request ID.
The record SHALL NOT be mutable or deletable through the application runtime.

#### Scenario: Lifecycle history durability

- **GIVEN** an Agent has been created, updated, archived, and restored
- **WHEN** its lifecycle records are inspected
- **THEN** each event remains present and ordered by occurrence time
- **AND** the application database role cannot update or delete those events
- **AND** archive and restore reasons and actors are available for verification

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

The Console SHALL load Agent lists, summaries, details, create/edit forms, lifecycle controls, archive,
and restore from the real authenticated API. All seed labels, notices, and read-only Agent limitations
SHALL be removed once the persistent registry is active.

#### Scenario: Console Agent creation

- **GIVEN** an authorized operator, admin, or owner is signed in to a verified tenant
- **WHEN** they complete the Agent creation form
- **THEN** the Agent is created through the API and appears in that tenant's persisted list

#### Scenario: Console archive and restore

- **GIVEN** an admin or owner is viewing an archived or active Agent in tenant A
- **WHEN** they choose archive or restore and provide a reason
- **THEN** the action is sent to the real API and the returned status is reflected in the UI
- **AND** the operator/auditor/viewer UI does not offer unauthorized actions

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
