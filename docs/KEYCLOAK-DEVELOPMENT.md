# Keycloak Development and Test Integration

This guide covers the local **test realm** used by backend development and Smoke tests. It does not
describe a production browser login flow.

## Security boundary

| Capability                             | Local test realm                                       | Production Console     |
| -------------------------------------- | ------------------------------------------------------ | ---------------------- |
| Direct Grant password token            | yes, test-only automation                              | **no**                 |
| Browser Authorization Code + PKCE      | implemented in Console (`enterprise-agent-os-console-test`) | Stage 6.0-A complete; real login requires running Keycloak/API |
| Real JWT signature/claims verification | yes                                                    | same backend validator |
| Production user federation / MFA       | no                                                     | not verified           |
| Test realm/client/user                 | disposable local infrastructure                        | not production         |

The Direct Grant client (`enterprise-agent-os-test-direct`) exists only in
`infrastructure/keycloak/realms/enterprise-agent-os-test-realm.json` and is mounted only by
`docker-compose.test.yml`. Never enable it for a production realm or reuse it as a browser login path.

No password, access token, refresh token, client secret, private key, or `.env` content belongs in
documentation, scripts, logs, or Git.

## 1. Prerequisites

- Docker Desktop with Compose v2
- `uv` and the locked backend environment
- `.env` created by `scripts/bootstrap.ps1`
- Local PostgreSQL migrated through `0007_agent_rls_grants`
- The API running as `eaos_app` (never the `eaos` migration role)

```powershell
cd E:\openSpec\enterprise-agent-os
pwsh -NoProfile -File scripts/bootstrap.ps1
```

Do not run the test Keycloak profile against a shared or production database.

## 2. Start PostgreSQL and the test realm

```powershell
docker compose up -d --wait postgres redis opa
docker compose -f docker-compose.yml -f docker-compose.test.yml --profile keycloak up -d --wait keycloak-db keycloak
```

Keycloak is exposed at `http://localhost:8180`. The test realm issuer is:

```text
http://localhost:8180/realms/enterprise-agent-os-test
```

The local database must be at Alembic `0007_agent_rls_grants` before creating local identities:

```powershell
pwsh -NoProfile -File scripts/migrate.ps1
uv run --directory backend alembic current
```

Verify discovery before troubleshooting anything else:

```powershell
Invoke-RestMethod http://localhost:8180/realms/enterprise-agent-os-test/.well-known/openid-configuration |
    Select-Object issuer, token_endpoint, jwks_uri
```

If the realm is missing, confirm the test overlay is in use; the base Compose profile intentionally
imports no realm.

## 3. Provision the test user

```powershell
pwsh -NoProfile -File scripts/provision-keycloak-test.ps1
```

This creates/reuses the real Keycloak user named by `KEYCLOAK_TEST_USER` in the test realm, resets its
test-only password, and verifies that the Direct Grant client issues a real Keycloak-signed token with
the API audience. It does not create a local user, tenant, or membership.

The test SPA client has Direct Grant disabled; that is deliberate.

## 4. Create a local developer identity, tenant, and membership

The backend maps `(issuer, subject)` to a local user. Run:

```powershell
pwsh -NoProfile -File scripts/provision-stage5-7-dev-tenant.ps1 `
  -TenantSlug "dev-agent-tenant" `
  -Role owner
```

This is a **development/test-only** utility. It:

1. creates/reuses the local user mapping for the Keycloak test user;
2. creates or updates the local `dev-agent-tenant` tenant;
3. creates an active Membership with the requested local role (`owner` by default).

It prints only the tenant ID, local user ID, and slug. It never prints the Keycloak password or token.

For separate role testing, use separate Keycloak users and memberships. Do not put Keycloak realm roles
in the authorization path: the local Membership role is authoritative.

## 5. Start the API

```powershell
pwsh -NoProfile -File scripts/dev-api.ps1
```

This starts PostgreSQL/Redis/OPA, runs the explicit migration using `eaos`, and starts Uvicorn on
`127.0.0.1:8000` with `eaos_app`. The API never auto-migrates and never authenticates with `eaos`.

Check liveness:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

## 6. Obtain a real test token

The following is a test-only Direct Grant example. It reads the password interactively and never prints
or persists it. Use it only against the test realm.

```powershell
$keycloak = "http://localhost:8180"
$realm = "enterprise-agent-os-test"
$directClient = "enterprise-agent-os-test-direct"
$testUser = "test-owner"

$secure = Read-Host "Keycloak test password for $testUser" -AsSecureString
$password = [System.Net.NetworkCredential]::new("", $secure).Password
$form = @{
    grant_type = "password"
    client_id = $directClient
    username = $testUser
    password = $password
    scope = "openid"
}
$tokenResponse = Invoke-RestMethod -Method Post `
    -Uri "$keycloak/realms/$realm/protocol/openid-connect/token" `
    -Body $form -ContentType "application/x-www-form-urlencoded"
$accessToken = $tokenResponse.access_token
```

`$accessToken` is memory-held for this PowerShell session. Do not assign it to a tracked file or a
shared environment file. If an example needs it, pass it through a process/session environment variable
such as `EAOS_ACCESS_TOKEN` and clear it when finished.

## 7. Call `/me`

```powershell
$me = Invoke-RestMethod -Method Get `
    -Uri "http://127.0.0.1:8000/api/v1/me" `
    -Headers @{ Authorization = "Bearer $accessToken" }
$me.data
```

Expected: `id` and `is_active`. No email, OIDC subject, roles, or raw claims are returned.

## 8. Discover tenants

`GET /api/v1/me/tenants` requires authentication but no `X-Tenant-ID`:

```powershell
$tenants = Invoke-RestMethod -Method Get `
    -Uri "http://127.0.0.1:8000/api/v1/me/tenants" `
    -Headers @{ Authorization = "Bearer $accessToken" }
$tenants.data.items
```

Only active memberships in active tenants are returned. Each item contains `tenant_id`,
`tenant_slug`, `tenant_name`, and the local membership `role`. A user with no active membership gets
an empty `items` list.

## 9. Select a tenant and call the Agent Registry

Use a tenant ID from the discovery response:

```powershell
$tenantId = $tenants.data.items |
    Where-Object { $_.tenant_slug -eq "dev-agent-tenant" } |
    Select-Object -First 1 -ExpandProperty tenant_id
if (-not $tenantId) { throw "No active dev-agent-tenant membership for this test user." }

$headers = @{
    Authorization = "Bearer $accessToken"
    "X-Tenant-ID" = $tenantId
}

Invoke-RestMethod -Method Get `
    -Uri "http://127.0.0.1:8000/api/v1/agents?page_size=10" `
    -Headers $headers
```

`X-Tenant-ID` is only a selector. The API verifies that the authenticated local user has an active
Membership in that active tenant. A valid token plus another tenant's UUID does not grant access; it
returns `403 tenant_access_denied`.

## 10. Run the copyable examples and Smoke Test

With `$accessToken` and `$tenantId` in the current session:

```powershell
$env:EAOS_API_BASE = "http://127.0.0.1:8000"
$env:EAOS_ACCESS_TOKEN = $accessToken
$env:EAOS_TENANT_ID = $tenantId
$env:EAOS_WRONG_TENANT_ID = [guid]::NewGuid().ToString()  # no membership -> 403 example
pwsh -NoProfile -File scripts/examples/agent-registry-api.ps1
```

The examples cover `/me`, `/me/tenants`, list/pagination/filter, create, detail, If-Match update, 412,
428, all lifecycle operations, events, 401/403/404/409/422, and archival cleanup. They never perform a
physical delete.

For a completely disposable database and automated checks:

```powershell
pwsh -NoProfile -File scripts/verify-stage5-7.ps1
# Stage 6.0 tenant discovery + credential isolation:
pwsh -NoProfile -File scripts/verify-stage6-0.ps1
```

This starts the real test Keycloak and a disposable PostgreSQL database, starts the API as `eaos_app`,
runs the smoke checks and PowerShell examples, then drops the database. It does not touch existing
tenant data.

Clear the test token from the process environment when finished:

```powershell
Remove-Item Env:EAOS_ACCESS_TOKEN -ErrorAction SilentlyContinue
```

## 11. Verify roles

The local role matrix is in `docs/ADR/0011-rbac.md`. To test a role safely:

1. create a separate Keycloak test user;
2. create a local user mapping;
3. add a Membership with that role in a dedicated tenant;
4. obtain a new token for that user;
5. exercise only that role's permitted operations.

Do not put `owner`, `admin`, or other local roles in Keycloak realm roles and expect them to authorize
the API. The backend ignores them and uses the local Membership.

## 12. Troubleshooting

| Symptom                         | Check                                                                          |
| ------------------------------- | ------------------------------------------------------------------------------ |
| `401` missing/invalid token     | bearer header, Keycloak realm, token expiry, `OIDC_ISSUER_URL`/audience        |
| `403` after valid token         | local user mapping, active Membership, active Tenant, local role               |
| `400 tenant_selection_required` | missing `X-Tenant-ID`                                                          |
| `400 invalid_tenant_selection`  | not a UUID, or duplicate `X-Tenant-ID`                                         |
| `404 agent_not_found`           | wrong UUID or Agent belongs to another tenant                                  |
| `409 agent_slug_conflict`       | slug already used in this tenant; archived slugs remain reserved               |
| `412 agent_revision_conflict`   | stale `If-Match`; GET current ETag and retry deliberately                      |
| `422`                           | request/config/reason validation; check field names and archive/restore reason |
| `428 if_match_required`         | add exactly one strong `If-Match: "agent-rN"`                                  |
| `503` readiness                 | PostgreSQL/Redis/OPA; run `GET /api/v1/health/ready`                           |
| Direct Grant rejected           | only test realm/direct client; do not use production clients                   |

For request correlation, use `meta.request_id` / `X-Request-ID`. Never include an access token in a
support request.

## 13. Production boundary

Production is expected to use Authorization Code + PKCE with memory-held browser tokens, a real
production realm, MFA/user federation policies, and a verified tenant selector. Those capabilities are
**not verified here** and remain Stage 6. The Console still has no browser login; it must not be
presented as authenticated.

The backend OIDC validator is shared, and Stage 5.6 verified real Keycloak-signed JWTs and `eaos_app`
against the local test realm. That is evidence for the backend path, not a production deployment
certification.
