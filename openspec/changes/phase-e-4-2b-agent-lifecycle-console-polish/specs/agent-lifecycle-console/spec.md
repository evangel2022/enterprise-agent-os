# Spec Delta — Agent Lifecycle Console

## ADDED Requirements

### Requirement: Capability copy matches implementation

The Registry and Detail SHALL describe Agent registration, lifecycle management, runtime execution,
and lifecycle evidence as available. Approval workflow, advanced policy binding, and compliance audit
SHALL remain explicitly deferred.

#### Scenario: Agent lifecycle is available

- **GIVEN** the Agent lifecycle API is implemented
- **WHEN** the Registry or Detail renders
- **THEN** it does not claim creation, lifecycle, or execution is unimplemented
- **AND** it does not claim the Agent record is read-only

#### Scenario: Deferred governance

- **GIVEN** Approval and Compliance Audit are not implemented
- **THEN** those capabilities remain Deferred
- **AND** lifecycle events are not described as complete compliance audit evidence

### Requirement: Permission-aware actions

Lifecycle, edit, create, and execution controls SHALL be shown only when the authenticated tenant role
maps to the corresponding backend permission. Lifecycle evidence SHALL be available only with
`audit:read`.

#### Scenario: Viewer

- **GIVEN** a viewer membership
- **THEN** no Create, Edit, Activate, Disable, Archive, Restore, Execute, or Lifecycle Evidence entry
  is shown

#### Scenario: Operator

- **GIVEN** an operator membership
- **THEN** Create, Edit, and Execute follow their permissions
- **AND** Activate, Disable, Archive, Restore, and Lifecycle Evidence are not shown

#### Scenario: Backend boundary

- **GIVEN** a forged or stale client request
- **THEN** the backend still returns 403 for unauthorized lifecycle operations

### Requirement: Lifecycle evidence

Detail SHALL display Created By, Updated By, and Archived By when present. Lifecycle records SHALL show
Actor User ID, action, from/to status, timestamp, revision, and request ID.

#### Scenario: No archived actor

- **GIVEN** an Agent is not archived
- **THEN** Archived By is not displayed

#### Scenario: Actor identity

- **GIVEN** a lifecycle event contains an actor UUID
- **WHEN** the event is displayed
- **THEN** the UUID is labeled as Actor User ID
- **AND** no UUID is presented as a human name

### Requirement: Server-side Registry filtering

Status, risk, and Agent type filters SHALL be sent to the tenant-scoped Agent API. Filter changes SHALL
reset cursor pagination; Load More SHALL retain the active filters. Tenant and all filter values SHALL
be represented in the query key.

#### Scenario: Filter change

- **GIVEN** multiple loaded pages
- **WHEN** status, risk, or type changes
- **THEN** a new first-page query is used with the new server filter

#### Scenario: Tenant switch

- **WHEN** the tenant changes
- **THEN** cached results from the previous tenant are not displayed as the new tenant's records

### Requirement: Demo content is not inserted

The recommended Supplier Risk Review Agent example SHALL be documentation only.

#### Scenario: Application startup

- **GIVEN** the Console application starts
- **WHEN** no user has created an Agent
- **THEN** no demo Agent is automatically created or modified
