# Spec Delta — Identity Authentication

## Purpose

Establish a verified enterprise principal for every protected Console and API operation using an
external OIDC provider, without trusting client assertions or unverified JWT contents.

## ADDED Requirements

### Requirement: Protected APIs require a valid bearer identity

Every non-health API route SHALL require a valid OIDC bearer access token. Health liveness and
readiness endpoints SHALL remain publicly accessible.

#### Scenario: Anonymous request is rejected

- **GIVEN** no bearer token is supplied
- **WHEN** a caller requests a non-health API route
- **THEN** the API returns HTTP 401 in the standard error envelope
- **AND** the response includes a `WWW-Authenticate: Bearer` challenge
- **AND** no protected data is returned

#### Scenario: Health remains public

- **GIVEN** no bearer token is supplied
- **WHEN** a caller requests `/api/v1/health` or `/api/v1/health/ready`
- **THEN** the request is processed without authentication
- **AND** the existing liveness/readiness contract and status codes are preserved

### Requirement: JWT signatures and algorithms are verified

The API SHALL verify the token signature against trusted provider keys and SHALL accept only a
configured allowlist of asymmetric signing algorithms.

#### Scenario: Token signature is invalid

- **GIVEN** a structurally valid token whose signature or payload has been altered
- **WHEN** the caller presents the token to a protected route
- **THEN** the API returns HTTP 401 `invalid_token`
- **AND** no identity is established

#### Scenario: Unsafe algorithm is rejected

- **GIVEN** a token uses `none` or an algorithm outside the configured allowlist
- **WHEN** the caller presents the token
- **THEN** the API rejects it with HTTP 401
- **AND** the API never accepts a token based only on decoded claims

### Requirement: Issuer and audience are validated

The API SHALL require the token `iss` to exactly match the trusted configured issuer and SHALL require
`aud` to contain the configured API audience.

#### Scenario: Wrong issuer

- **GIVEN** a correctly signed token from a different issuer
- **WHEN** it is presented to the API
- **THEN** the API returns HTTP 401
- **AND** no local principal is resolved

#### Scenario: Wrong audience

- **GIVEN** a correctly signed token that does not include the configured API audience
- **WHEN** it is presented to the API
- **THEN** the API returns HTTP 401
- **AND** the token is not accepted for API access

### Requirement: Token time claims are enforced

The API SHALL enforce expiration and not-before constraints, validate issued-at, and apply only a
small configured clock skew.

#### Scenario: Expired token

- **GIVEN** an otherwise valid token whose expiration time has passed beyond the allowed skew
- **WHEN** it is presented to a protected route
- **THEN** the API returns HTTP 401
- **AND** the error envelope distinguishes an expired/invalid token from missing credentials

#### Scenario: Future not-before claim

- **GIVEN** an otherwise valid token with a not-before time later than the allowed clock skew
- **WHEN** it is presented to a protected route
- **THEN** the API rejects it with HTTP 401

### Requirement: Signing keys can rotate without restart

The API SHALL fetch trusted signing keys from the configured JWKS endpoint, cache them, and refresh the
cache when an unknown signing-key identifier appears, subject to bounded retry behavior.

#### Scenario: Provider rotates signing keys

- **GIVEN** a new token is signed by a key not yet present in the API cache
- **WHEN** the token is presented to a protected route
- **THEN** the API refreshes JWKS once
- **AND** accepts the token only after its signature and all claims validate

#### Scenario: JWKS is unavailable

- **GIVEN** the trusted JWKS endpoint cannot be reached and no valid cached key can verify the token
- **WHEN** a protected route is requested
- **THEN** the API fails closed with an unavailable identity-provider error
- **AND** it never treats the caller as anonymous, authenticated, or authorized by default

### Requirement: Local principals map from issuer and subject

After cryptographic validation, the API SHALL resolve one local user by the exact pair of OIDC issuer
and subject. Email or username SHALL NOT be used to link identities. Unknown subjects SHALL be denied.

#### Scenario: Provisioned principal

- **GIVEN** a valid token whose `(issuer, subject)` matches an active local user
- **WHEN** the caller accesses a protected route
- **THEN** the API establishes that local user as the authenticated principal

#### Scenario: Unknown principal

- **GIVEN** a valid token from the trusted issuer whose subject has no local user
- **WHEN** the caller accesses a protected route
- **THEN** the API returns HTTP 403 `user_not_provisioned`
- **AND** it does not create a local user automatically

#### Scenario: Inactive principal

- **GIVEN** a valid token mapped to a local user marked inactive
- **WHEN** the caller accesses a protected route
- **THEN** the API denies access with HTTP 403

### Requirement: User identity data is minimized and not discoverable

The system SHALL treat local users as a global identity directory, resolve identities only by
`(issuer, subject)`, and SHALL NOT expose a user list, user search, email-based identity lookup, OIDC
issuer/subject, or raw token claims through ordinary business APIs.

#### Scenario: Current-user profile only

- **GIVEN** an authenticated principal
- **WHEN** the Console requests `/api/v1/me`
- **THEN** the response contains only that principal's minimal local profile
- **AND** it contains no email, OIDC issuer, OIDC subject, or raw token claims

#### Scenario: Current-user tenant discovery

- **GIVEN** an authenticated principal
- **WHEN** the Console requests `/api/v1/me/tenants`
- **THEN** the response contains only that principal's active memberships in active tenants
- **AND** it contains tenant ID/slug/name and local role only
- **AND** it requires no `X-Tenant-ID` and does not expose another user's memberships

#### Scenario: No user directory

- **GIVEN** any ordinary authenticated business caller
- **WHEN** they look for a user listing or arbitrary user lookup API
- **THEN** no such business endpoint exists
- **AND** user identity resolution occurs only through the authentication identity boundary

#### Scenario: Agent response minimization

- **GIVEN** an Agent was created by another local user
- **WHEN** an authorized user retrieves the Agent
- **THEN** creator display information contains only the minimum local fields required by the UI
- **AND** it does not contain that user's email, OIDC issuer, or OIDC subject

### Requirement: Test authentication clients are isolated from production

Direct Access Grant test clients SHALL exist only in a dedicated test realm/profile and SHALL NOT be
enabled on the development or production SPA client. Test credentials SHALL come only from a controlled
test environment and SHALL NOT be committed.

#### Scenario: Test-only direct access

- **GIVEN** the test realm and test client configuration
- **WHEN** automated API security tests obtain tokens
- **THEN** the tokens are issued by a real Keycloak test realm
- **AND** the development and production SPA clients still require Authorization Code + PKCE
- **AND** no test password is present in the repository

#### Scenario: Browser login path

- **GIVEN** a user signing in to the Console
- **WHEN** the browser OIDC flow starts
- **THEN** the Console uses Authorization Code Flow with PKCE S256
- **AND** Direct Access Grant is not available as a Console login method

### Requirement: Authentication and authorization failures are distinct

The API SHALL distinguish missing/invalid credentials from an authenticated principal that lacks a
required permission or tenant membership.

#### Scenario: Authenticated but unauthorized

- **GIVEN** a valid token and active local user
- **WHEN** the user requests a resource or tenant action they are not authorized to access
- **THEN** the API returns HTTP 403 or HTTP 404 according to the resource-disclosure rule
- **AND** the response does not falsely describe the caller as unauthenticated

### Requirement: Console provides real OIDC login and logout

The Console SHALL use the Authorization Code Flow with PKCE for a public client, establish a verified
session, show the current principal, and support logout. Tokens SHALL NOT be persisted in browser
storage other than transient OIDC state.

#### Scenario: Sign-in

- **GIVEN** an unauthenticated visitor opens a protected Console route
- **WHEN** they choose to sign in
- **THEN** the browser is redirected to the configured identity provider using Authorization Code Flow
  with PKCE
- **AND** the callback establishes a verified session
- **AND** the requested protected route becomes available

#### Scenario: Sign-out

- **GIVEN** an authenticated Console session
- **WHEN** the user chooses sign out
- **THEN** the application clears its auth and tenant state and tenant-scoped query caches
- **AND** it performs RP-initiated logout with the identity provider where configured
- **AND** the user is returned to a public sign-in screen

#### Scenario: Session expires

- **GIVEN** an authenticated user whose access token expires or is rejected
- **WHEN** the next API request returns HTTP 401
- **THEN** the Console clears protected data and prompts re-authentication or performs a bounded silent
  renewal
- **AND** it does not continue showing stale tenant data as if still authorized

### Requirement: Identity secrets and tokens are protected

The system SHALL NOT commit production identity secrets or write access tokens, refresh tokens,
authorization codes, or JWKS payloads to logs, URLs, local storage, or source control.

#### Scenario: Reproducible local configuration

- **GIVEN** a developer bootstraps a fresh local environment
- **WHEN** Keycloak and the API are started from the documented configuration
- **THEN** local secrets are generated into the ignored environment file
- **AND** the realm import contains no production secret
- **AND** dev-only test identities are clearly isolated from production instructions
