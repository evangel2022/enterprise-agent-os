# Phase 1-B Stage 3 — Security Review

- **Scope:** OIDC resource-server authentication, JWT/JWKS, IdentityRepository, `/me`
- **Base commit:** `b800bd303f43a55742cb595cf5875039b273ac84`
- **Date:** 2026-11-05
- **Status:** PASS for the defined Stage 3 backend scope

## 1. Trust Boundary

The only accepted identity assertion is a cryptographically verified OIDC access token whose exact
issuer, audience, expiry, issued-at, subject, and signature match the configured provider. The local
principal is resolved from the exact `(oidc_issuer, oidc_subject)` pair.

The API never trusts:

- a client-supplied `user_id`, `tenant_id`, email, or username;
- decoded-but-unverified JWT claims;
- a token-supplied `jku`/`x5u` key URL;
- a token algorithm chosen without an explicit configured allowlist.

## 2. Controls and Evidence

| Control                 | Implementation                                                      | Verification                                  |
| ----------------------- | ------------------------------------------------------------------- | --------------------------------------------- |
| Algorithm allowlist     | explicit `OIDC_ALLOWED_ALGORITHMS`; `none`/HMAC rejected            | `test_jwt.py`; config tests                   |
| Signature               | PyJWT + cryptography with trusted JWKS key                          | valid/invalid sign tests; real Keycloak token |
| Issuer/audience         | exact issuer and required audience                                  | unit tests; real Keycloak `/me`               |
| Expiry / nbf / iat      | required exp/iat, nbf when present, skew, future iat                | unit tests; real token                        |
| Subject                 | required non-empty bounded subject                                  | unit tests                                    |
| Key selection           | configured JWKS only; `kid` required                                | unit tests; real Keycloak                     |
| Key rotation            | refresh once on unknown `kid`, cooldown, TTL                        | unit tests; real Admin API-added key          |
| JWKS outage             | fail closed, no anonymous fallback                                  | unit test                                     |
| Token/key URL injection | reject `jku`, `x5u`, critical headers                               | unit tests                                    |
| Token length            | bounded                                                             | validator code                                |
| No raw token logging    | validator/security logs only outcome/category/user ID               | code review; log sample                       |
| Identity mapping        | exact pair, active filter, four-column projection                   | repository tests; real DB                     |
| No email linking        | repository has no email input/selection                             | tests; code review                            |
| No JIT                  | no create/update path; unknown user 403                             | unit/API tests; real pre-provision 403        |
| Unknown/inactive denial | 403 without local row                                               | unit/API tests; real inactive 403             |
| Error distinction       | 401 challenge vs 403 unprovisioned vs 503 provider unavailable      | API tests                                     |
| Health public           | public router only                                                  | health tests                                  |
| DB least privilege      | app role unchanged; table-level select false; approved columns only | live DB checks                                |
| CORS                    | `Authorization` allowed; existing origins only                      | code review/config                            |
| Direct Grant isolation  | test-only realm/client; SPA client rejects password grant           | Keycloak provision script/log                 |

## 3. Real Integration Evidence

- Real Keycloak test realm issuer:
  `http://localhost:8180/realms/enterprise-agent-os-test`
- Real direct-client access token issued with API audience and subject.
- Before local provisioning: valid token to `/me` returned `403 user_not_provisioned`.
- Explicit bootstrap-role local user provisioning, then `/me` returned `200` with only
  `id` and `is_active`.
- Anonymous `/me` and invalid token returned `401` with a bearer challenge.
- Inactive local user returned `403 user_not_provisioned`.
- Authenticated `/agents` returned `200`; unauthenticated agents returned `401`.
- Clean-volume project repeated the same flow at issuer `http://localhost:18180/...` and API port
  `18000`.
- A real Keycloak Admin API key provider was added; the new token had a new `kid`; the API refreshed
  JWKS and `/me` returned `200`; the test component was then deleted (HTTP 204).

Raw local logs (ignored from Git, no token material):

- `evidence/stage-3/verify-oidc-api.log`
- `evidence/stage-3/clean-verify-oidc-api.log`
- `evidence/stage-3/real-oidc-integration.log`
- `evidence/stage-3/key-rotation.log`
- `evidence/stage-3/keycloak-provision.log`
- `evidence/stage-3/api-runtime.log`
- `evidence/stage-3/db-app-checks.log`

## 4. Database Projection

The repository selects only:

```sql
users.id, users.is_active, users.oidc_issuer, users.oidc_subject
```

and filters:

```sql
oidc_issuer = :issuer AND oidc_subject = :subject AND is_active = true
```

The SQLite projection test asserts that `email`, `display_name`, timestamps, and `users.*` are absent.
The real `eaos_app` connection can select exactly the four allowed columns and is denied on email,
display_name, table-level select, writes, DDL, and `SET ROLE eaos`.

## 5. Residual Risks / Boundaries

1. **Console login is not implemented in Stage 3.** The Console still has no browser OIDC flow; the
   Playwright suite uses a test-only bearer token injected into the test process. This is not a product
   authentication UI and must not be described as one.
2. **Tenant/RBAC/RLS are not implemented.** Stage 3 authenticates a global user; it does not authorize
   tenant membership or Agent capabilities. The DB role remains restricted from tenant/membership data.
3. **Local test provisioning is explicit.** A test-only script inserts the matching local user through
   the bootstrap role. No production provisioning/self-service path exists.
4. **Keycloak is test/local mode.** Production TLS, clustering, realm governance, and client hardening
   remain deployment work.
5. **JWKS cache is per-process.** Multiple API replicas each cache independently; rotation uses bounded
   refresh, not a shared cache.
6. **Compromised application credentials** could still query the four allowed identity columns. RLS and
   broader least-privilege controls remain future work.
7. **Direct Grant** is enabled only on the explicit test realm/direct client and is not a Console or
   production login method.

No real credentials, private keys, tokens, or email/display data were exposed in API responses or logs.
