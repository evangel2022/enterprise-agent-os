# Stage 2 — Keycloak Infrastructure Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Result:** **PASS** — Keycloak 26.8.1, isolated Keycloak PostgreSQL, host port 8180, test realm,
  test clients, and genuine Direct Access Grant token were verified.
- **Not implemented:** application OIDC login or JWT validation. Keycloak infrastructure is not API
  authentication.

## 1. Image and Runtime

| Item            | Actual value                                                                                               |
| --------------- | ---------------------------------------------------------------------------------------------------------- |
| Reference       | `quay.io/keycloak/keycloak:26.8.1@sha256:3f3c5f8e03c614774b4bd9173b88391fefa4153bfc010d8012d59ad825377332` |
| Image digest    | `sha256:3f3c5f8e03c614774b4bd9173b88391fefa4153bfc010d8012d59ad825377332`                                  |
| Runtime         | Keycloak 26.8.1, Quarkus, development mode                                                                 |
| Container       | `enterprise-agent-os-keycloak-1`                                                                           |
| Health          | `healthy` after readiness probe fix                                                                        |
| Host mapping    | `127.0.0.1:8180 -> 8080/tcp`                                                                               |
| Management port | `9000` inside container only                                                                               |
| Resource limits | 2 GB memory / 2 CPUs                                                                                       |

The first health check used `curl`, which is absent from the image, so the container was correctly
reported `unhealthy` while the HTTP endpoint was actually ready. The probe was changed to a bash
`/dev/tcp` readiness request against `/health/ready`; the container then became healthy. This is recorded
rather than hidden.

Raw:

- [keycloak-pull.log](evidence/stage-2/keycloak-pull.log)
- [keycloak-start.log](evidence/stage-2/keycloak-start.log)
- [keycloak-health.log](evidence/stage-2/keycloak-health.log)
- [keycloak-health-fix.log](evidence/stage-2/keycloak-health-fix.log)

## 2. Dedicated Database and Network Boundary

`keycloak-db` is a separate PostgreSQL 16 service with its own named volume
`enterprise-agent-os_keycloak-db-data`.

| Boundary                  | Actual                                                        |
| ------------------------- | ------------------------------------------------------------- |
| Database                  | `keycloak`                                                    |
| DB role                   | `keycloak` (separate from `eaos`/`eaos_app`)                  |
| DB volume                 | `enterprise-agent-os_keycloak-db-data`                        |
| Host DB port              | none                                                          |
| Network                   | `enterprise-agent-os_keycloak-internal` only; marked internal |
| Keycloak networks         | default + keycloak-internal                                   |
| DB connectivity           | PASS — 101 Keycloak tables present                            |
| App DB credentials reused | no                                                            |

The Keycloak DB is not published to the host and cannot be reached from the default application
network directly. Keycloak itself is published only on the loopback host interface at 8180.

Raw:

- [keycloak-infra-verification.log](evidence/stage-2/keycloak-infra-verification.log)
- [keycloak-resource-restart.log](evidence/stage-2/keycloak-resource-restart.log)

## 3. Test Realm Import Isolation

The base Compose topology has the Keycloak service behind the `keycloak` profile and mounts **no**
realm. `docker-compose.test.yml` is the only tracked topology that mounts
`infrastructure/keycloak/realms` to `/opt/keycloak/data/import`.

| Check                                                  | Result                                      |
| ------------------------------------------------------ | ------------------------------------------- |
| Base Keycloak volume targets (with `keycloak` profile) | none                                        |
| Test overlay volume targets                            | `/opt/keycloak/data/import`                 |
| Base Config validation                                 | exit 0                                      |
| Test overlay Config validation                         | exit 0                                      |
| Realm import log                                       | `Realm 'enterprise-agent-os-test' imported` |

Discovery:

```text
issuer=http://localhost:8180/realms/enterprise-agent-os-test
authorization_endpoint=http://localhost:8180/realms/enterprise-agent-os-test/protocol/openid-connect/auth
token_endpoint=http://localhost:8180/realms/enterprise-agent-os-test/protocol/openid-connect/token
jwks_uri=http://localhost:8180/realms/enterprise-agent-os-test/protocol/openid-connect/certs
```

Raw:

- [keycloak-compose-config.log](evidence/stage-2/keycloak-compose-config.log)
- [keycloak-infra-verification.log](evidence/stage-2/keycloak-infra-verification.log)

## 4. Clients and Direct Access Isolation

The test realm contains:

1. `enterprise-agent-os-test-direct` — public, test-only, Direct Access Grant enabled, standard flow
   disabled;
2. `enterprise-agent-os-console-test` — public test SPA, standard Authorization Code + PKCE enabled,
   Direct Access Grant explicitly disabled.

A genuine password grant against the test-direct client returned a real Keycloak access token with:

- expected test-realm issuer;
- `aud` containing `enterprise-agent-os-api`;
- a non-empty `sub`.

A password grant attempt against the test SPA client was rejected with an HTTP error and no token.
The test realm has no production clients; the test overlay is not used by the base topology.

Raw: [keycloak-realm-client-tests.log](evidence/stage-2/keycloak-realm-client-tests.log).

## 5. Test User and Secret Handling

- Test user `test-owner` was created through the real Keycloak Admin API in the test realm only.
- Its password was generated into the ignored `.env`; it is never printed by the provisioning script.
- The realm JSON contains no users or passwords.
- The test user is not provisioned into the application `users` table; local identity mapping remains
  Stage 3 work.
- Keycloak admin, Keycloak DB, app DB, and test-user secrets are distinct (verified without printing
  them).
- `git grep` found no Stage 2 secret values in tracked files.

## 6. Configuration Warning and Limitations

Logged warning: Keycloak reports that hostname v1 options (including `KC_HOSTNAME_PORT`) are still in use.
The resulting issuer is correct at `http://localhost:8180/realms/enterprise-agent-os-test`; this is a
local development warning, not a security acceptance claim. A future deployment should migrate to the
current hostname configuration model.

Limitations:

- No production Keycloak hosting/TLS/realm is claimed.
- Keycloak test realm was mounted only for this verification; the base stack does not import it.
- No application OIDC, JWT validation, `/me`, login, or API authorization is implemented.
- Direct Access Grant is test-only; browser login uses PKCE.
- The API image build was blocked separately, so the API was not pointed at this Keycloak instance.
- All local Keycloak containers were stopped after verification; the Keycloak DB volume remains.
