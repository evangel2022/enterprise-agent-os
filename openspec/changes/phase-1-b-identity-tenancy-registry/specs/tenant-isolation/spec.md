# Spec Delta — Tenant Isolation

## Purpose

Guarantee that every authenticated user can access only explicitly verified tenants and tenant-owned
data, with enforcement that survives direct database access through the API runtime role.

## ADDED Requirements

### Requirement: Tenant selection is untrusted input

A tenant identifier supplied by the client SHALL be treated only as a requested tenant selection. The
server SHALL verify the authenticated principal's membership before any tenant-scoped data operation.

#### Scenario: Valid tenant selection

- **GIVEN** an authenticated user with an active membership in tenant A
- **WHEN** the user selects tenant A and calls a tenant-scoped API
- **THEN** the request is authorized for tenant A

#### Scenario: Foreign tenant selection

- **GIVEN** an authenticated user who is not a member of tenant B
- **WHEN** the user requests tenant B
- **THEN** the API denies the request
- **AND** no tenant B data is returned or modified

#### Scenario: Missing tenant selection

- **GIVEN** an authenticated user
- **WHEN** they call a tenant-scoped API without a tenant selection
- **THEN** the API rejects the request without executing a tenant-scoped query

### Requirement: The database runtime role is least-privileged

The API SHALL connect to PostgreSQL through an application role that is not a superuser, does not have
`BYPASSRLS`, does not own application tables or the database, and cannot perform schema DDL.

#### Scenario: Inspecting the runtime role

- **GIVEN** the configured API database credentials
- **WHEN** the role attributes and ownership are queried
- **THEN** the role is not superuser
- **AND** it does not have `BYPASSRLS`
- **AND** it is not the owner of tenant or agent tables

#### Scenario: Runtime role attempts schema change

- **GIVEN** the application runtime role
- **WHEN** it attempts to alter or drop an application table, disable RLS, or change table ownership
- **THEN** PostgreSQL denies the operation

### Requirement: Tenant context is transaction-local

Tenant and user context SHALL be established within the same transaction as the protected operation
using transaction-local PostgreSQL settings. Session-level tenant state SHALL NOT be used.

#### Scenario: Successful request cleanup

- **GIVEN** a completed request scoped to tenant A using a pooled database connection
- **WHEN** that connection is reused by a request with no tenant context
- **THEN** tenant A context is absent
- **AND** tenant-scoped queries return no rows

#### Scenario: Failed request cleanup

- **GIVEN** a transaction scoped to tenant A that fails and rolls back
- **WHEN** the same pooled connection is used for a subsequent request
- **THEN** no tenant A context remains
- **AND** the next request can establish only its own verified context

### Requirement: PostgreSQL RLS enforces tenant boundaries

Tenant-sensitive tables SHALL have row-level security enabled and forced for the application role, and
RLS SHALL require both validated tenant context and current-user tenant membership for reads and writes.

#### Scenario: Tenant-local access

- **GIVEN** a verified context for tenant A and a current user who is a member of tenant A
- **WHEN** tenant A's user reads or writes tenant A records
- **THEN** the operation succeeds subject to the user's role permissions

#### Scenario: Cross-tenant read

- **GIVEN** a verified context for tenant A
- **WHEN** a query attempts to read a record owned by tenant B
- **THEN** RLS hides the record
- **AND** the API does not disclose that the record exists

#### Scenario: Cross-tenant update or delete

- **GIVEN** a verified context for tenant A
- **WHEN** an update or archive/restore operation targets a tenant B record
- **THEN** the operation affects zero rows or is rejected
- **AND** tenant B data is unchanged

#### Scenario: Wrong tenant context

- **GIVEN** a valid user context and a tenant GUC for a tenant where that user has no membership
- **WHEN** a tenant-scoped database query or write executes
- **THEN** no tenant-owned or lifecycle rows are visible
- **AND** writes are rejected

#### Scenario: Wrong user/tenant combination

- **GIVEN** a user GUC for a member of tenant A and a tenant GUC for tenant B
- **WHEN** an agent query or write executes
- **THEN** RLS denies access even though both individual values are syntactically valid
- **AND** no application filter is required for the database to reject the combination

### Requirement: Missing context defaults to deny

The absence of a validated user or tenant context SHALL deny access to tenant-sensitive rows and writes;
it SHALL NOT be interpreted as unrestricted or cross-tenant access.

#### Scenario: Direct query without context

- **GIVEN** an application-role database connection with no user or tenant context
- **WHEN** it queries tenant membership, tenant, Agent, or lifecycle tables
- **THEN** no protected rows are visible
- **AND** inserts or updates requiring a tenant are rejected

#### Scenario: Missing user context only

- **GIVEN** an application-role connection with a tenant GUC but no user GUC
- **WHEN** it queries Agent records
- **THEN** no Agent rows are visible
- **AND** writes are rejected

#### Scenario: Missing tenant context only

- **GIVEN** an application-role connection with a valid user GUC but no tenant GUC
- **WHEN** it queries Agent records
- **THEN** no Agent rows are visible
- **AND** writes are rejected

#### Scenario: Membership lookup bootstrap

- **GIVEN** an authenticated local principal whose tenant has not yet been verified
- **WHEN** the backend reads its own memberships
- **THEN** only membership rows for that principal are visible
- **AND** the policy does not recursively query tenant membership through another tenant policy

### Requirement: Pooled connections cannot retain or cross tenant context

Transaction-local context and connection reuse SHALL prevent tenant context leakage between requests,
including rollback and concurrent reuse scenarios.

#### Scenario: Sequential pool reuse

- **GIVEN** a single pooled connection used first for tenant A, then without context, then for tenant B
- **WHEN** each operation completes
- **THEN** the context-free operation sees no tenant data
- **AND** the tenant B operation sees only tenant B data
- **AND** tenant A context does not survive the completed transaction

#### Scenario: Concurrent pool isolation

- **GIVEN** concurrent tenant A and tenant B requests sharing a small connection pool
- **WHEN** both execute tenant-scoped queries
- **THEN** each request sees only its own tenant's data
- **AND** no request can observe the other request's GUC state

#### Scenario: Rollback cleanup

- **GIVEN** a tenant A transaction that raises and rolls back after context is set
- **WHEN** the connection is reused
- **THEN** both user and tenant GUCs are absent
- **AND** a subsequent query cannot see tenant A data

### Requirement: Tenant roles govern permitted actions

Tenant membership SHALL carry exactly one of `owner`, `admin`, `operator`, `auditor`, or `viewer`, and
the API SHALL authorize tenant capabilities from the verified membership role.

#### Scenario: Viewer restrictions

- **GIVEN** a user with viewer role in tenant A
- **WHEN** they attempt an Agent write operation
- **THEN** the API denies the operation
- **AND** reads allowed to viewers remain available

#### Scenario: Operator scope

- **GIVEN** a user with operator role in tenant A
- **WHEN** they create an Agent or edit Agent metadata/configuration within the allowed lifecycle state
- **THEN** the operation is allowed according to the ADR-0011 matrix
- **AND** operations outside the operator permission set are denied

#### Scenario: Auditor scope

- **GIVEN** a user with auditor role in tenant A
- **WHEN** they read Agent/audit/member data allowed by ADR-0011
- **THEN** reads are allowed
- **AND** Agent writes and lifecycle changes are denied

#### Scenario: Tenant administrator

- **GIVEN** a user with owner or admin role in tenant A
- **WHEN** they manage tenant A Agents, including lifecycle, archive, and restore
- **THEN** the operations are authorized according to the Agent rules
- **AND** the same operations remain denied in tenant B

### Requirement: Tenant discovery is membership-scoped

The API SHALL expose the current user's own tenant memberships and associated tenant names without
exposing tenants or memberships of other users.

#### Scenario: Current user profile

- **GIVEN** an authenticated local principal
- **WHEN** the Console requests `/api/v1/me/tenants`
- **THEN** the response contains that principal's active memberships in active tenants
- **AND** it does not include other users' memberships or arbitrary tenant records
- **AND** it does not require `X-Tenant-ID` or set `eaos.tenant_id`

### Requirement: Tenant context cannot be spoofed through request data

User identity and tenant ownership SHALL be derived from the verified token and server-side membership
lookup, not from request bodies, query parameters, or unverified JWT tenant claims.

#### Scenario: Tenant ID in a write body

- **GIVEN** a request body includes a foreign tenant identifier
- **WHEN** an authenticated Agent write is performed
- **THEN** the supplied tenant field is rejected or ignored
- **AND** the record is written only under the verified tenant context

#### Scenario: User ID in request data

- **GIVEN** a request includes an arbitrary user or creator identifier
- **WHEN** an Agent is created
- **THEN** the server derives the creator from the authenticated principal
- **AND** it never accepts the caller-supplied user as the creator
