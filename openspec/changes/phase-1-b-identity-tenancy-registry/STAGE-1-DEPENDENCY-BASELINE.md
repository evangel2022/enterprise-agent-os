# Stage 1 Dependency Baseline — Locked Toolchain, Packages, and Images

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Status:** Existing baseline recorded; planned OIDC dependencies installed and locked; no OIDC
  implementation or Keycloak deployment exists
- **Constraint:** no Phase 1-A dependency was upgraded

## 1. Toolchain Baseline

| Component        | Actual version   | Notes                                               |
| ---------------- | ---------------- | --------------------------------------------------- |
| Node.js          | v26.13.0         | Used for all frontend and Playwright commands       |
| pnpm             | 12.9.1           | Workspace + lockfile verification                   |
| Python (default) | 3.14.4           | **Not** the backend runtime; outside `>=3.12,<3.13` |
| Python 3.12      | 3.12.10          | Selected by backend uv environment                  |
| uv               | 0.12.3           | Frozen sync and backend test runner                 |
| Docker Engine    | 29.9.2           | Docker Desktop on Windows, linux containers         |
| Docker Compose   | v5.6.1           | Existing Phase 1-A services                         |
| Git              | 2.56.0.windows.3 | Baseline `master`, HEAD `060755c`                   |
| OpenSpec         | 1.16.0           | Strict validation passed                            |

Raw: [environment-versions.txt](evidence/stage-1/environment-versions.txt).

## 2. Existing Phase 1-A Dependency Baseline

### Backend direct dependencies (unchanged)

| Package               | Pin     |
| --------------------- | ------- |
| `alembic`             | 1.16.4  |
| `asyncpg`             | 0.30.0  |
| `fastapi`             | 0.116.1 |
| `httpx`               | 0.28.1  |
| `pydantic`            | 2.11.7  |
| `pydantic-settings`   | 2.10.1  |
| `redis`               | 6.2.0   |
| `sqlalchemy[asyncio]` | 2.0.41  |
| `uvicorn[standard]`   | 0.35.0  |
| dev: `aiosqlite`      | 0.21.0  |
| dev: `pytest`         | 8.4.1   |
| dev: `pytest-asyncio` | 1.1.0   |
| dev: `ruff`           | 0.12.4  |

### Frontend direct dependencies (unchanged)

Console: React 19.2.4, React DOM 19.2.4, React Router DOM 7.13.1, TanStack Query 5.106.0, Zustand
5.0.16, React Hook Form 7.91.0, Zod 4.6.7, Recharts 3.8.1, lucide-react 1.68.0, Vite 8.0.0,
TypeScript 5.9.3, Vitest 4.1.2, Playwright 1.64.1, Tailwind 4.2.1.

The complete direct-dependency inventories are in the package manifests; Stage 1 changed only the four
additions documented below.

## 3. New Locked Dependencies

The Stage 1 instruction required dependency locking without OIDC implementation. The libraries are now
available to later stages but are **not imported by any application source** and do not implement auth.

### Backend

| Package         | Exact pin | Actual installed    | Verification                              |
| --------------- | --------- | ------------------- | ----------------------------------------- |
| `pyjwt[crypto]` | 2.15.1    | PyJWT 2.15.1        | `uv sync --frozen` + import version smoke |
| `cryptography`  | 50.0.2    | cryptography 50.0.2 | same                                      |

The extra installs `cffi==2.1.1` and `pycparser==3.12` transitively. Backend pytest (22 tests), Ruff,
and formatting pass in the Python 3.12 environment. No JWT validation code exists yet, so this is a
compatibility/install verification only.

### Frontend

| Package              | Exact pin | Actual installed | Verification                            |
| -------------------- | --------- | ---------------- | --------------------------------------- |
| `oidc-client-ts`     | 3.5.0     | 3.5.0            | frozen pnpm install + workspace listing |
| `react-oidc-context` | 3.3.1     | 3.3.1            | frozen pnpm install + workspace listing |

ESLint, TypeScript, Vitest (16 tests), Prettier, and the Vite production build pass with these packages
present but unused. No AuthProvider, callback, login, or token behavior exists yet.

### Lockfile integrity

| Lockfile          | SHA-256 before                                                     | SHA-256 after                                                      |
| ----------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------ |
| `pnpm-lock.yaml`  | `6FE9372839A6D610F61501B97AAACA6D5538036B97B18110AE0BF46F72E5CAD4` | `9A004C7617258702A9710C35EA2301235DEF3216012702E6F089AE4412F884DE` |
| `backend/uv.lock` | `0F79249000CF1C830DC7122830D56A5A63CB71B552B853693C394F69F08E3288` | `89ABECE34C6B526DFC5C489D04276DC3F4B66531403C76BBA6AFC6276A319CF7` |

Frozen validation results:

- `pnpm install --frozen-lockfile`: PASS — lockfile up to date.
- `uv sync --directory backend --frozen`: PASS.
- pnpm reported its lockfile supply-chain policy check passed; this is package-manager policy evidence,
  **not** a vulnerability audit.
- `uv run --directory backend python -c ...`: PyJWT 2.15.1 and cryptography 50.0.2 imported successfully.

Raw:

- [dependency-add.log](evidence/stage-1/dependency-add.log)
- [dependency-frozen-check.log](evidence/stage-1/dependency-frozen-check.log)
- [dependency-lock.txt](evidence/stage-1/dependency-lock.txt)

## 4. Container Image Baseline

### Existing application dependencies

| Image      | Tag                          | Local image ID                                                            | Baseline role                      |
| ---------- | ---------------------------- | ------------------------------------------------------------------------- | ---------------------------------- |
| PostgreSQL | `postgres:16-alpine`         | `sha256:0cefaabd882e42bcb2a2f3dc56d3ce4770560ba62fd7f197f1a2e008fd5731ab` | Application DB; migration baseline |
| Redis      | `redis:7.4-alpine`           | `sha256:8da19c7399dca900c6822a1cf30f9d2285585e2c4b457ff4095b0f4500054d3f` | Existing readiness dependency      |
| OPA        | `openpolicyagent/opa:1.22.0` | `sha256:895872de1e8dc5b82e04f9410d2d1ada2f72d28fdcdba0e8789d91cfc27ec0d0` | Existing readiness dependency      |

These were not upgraded. They started healthy for the baseline/E2E runs and were stopped afterwards.

### Planned Keycloak image

| Item                            | Value                                                                     |
| ------------------------------- | ------------------------------------------------------------------------- |
| Reference                       | `quay.io/keycloak/keycloak:26.8.1`                                        |
| Multi-architecture index digest | `sha256:3f3c5f8e03c614774b4bd9173b88391fefa4153bfc010d8012d59ad825377332` |
| `linux/amd64` manifest          | `sha256:de6ed510b59cfcd25f129ba4118696fa10d4165eee921a8d846178b6d35d30f7` |
| `linux/arm64` manifest          | `sha256:e1c1331f4a3e826016bdee2193335ed21685f0fd075c70bcb4d8fa7eeba9e1b4` |
| Pull/run in Stage 1             | No; manifest inspected only                                               |
| Compose integration             | Not added; Stage 2                                                        |
| Realm/client                    | Not created                                                               |

Raw: [keycloak-image.txt](evidence/stage-1/keycloak-image.txt).

The recommended future pin is the multi-architecture digest, so a Compose pull does not silently change
content:

```text
quay.io/keycloak/keycloak:26.8.1@sha256:3f3c5f8e03c614774b4bd9173b88391fefa4153bfc010d8012d59ad825377332
```

## 5. Configuration and Secrets Baseline

- `.env` exists locally and is not tracked; Stage 1 did not modify it.
- Only its key names were inspected. No value was printed or written to evidence.
- It has no Keycloak admin, Keycloak DB, OIDC client, or test-user settings yet.
- No Keycloak realm, test password, DB password, or OIDC client secret was added to Git.
- Expected Stage 2 additions: Keycloak admin/DB secrets, `eaos_app` credential, dev/test identities,
  issuer/audience/JWKS/callback configuration. These must be generated into ignored files or CI secret
  storage, never checked in.
- `eaos_app` does not exist yet; the current application DB credential remains `eaos`.

## 6. Compatibility and Verification Level

| Claim                                                              | Status                                         |
| ------------------------------------------------------------------ | ---------------------------------------------- |
| Backend packages install under Python 3.12 with the existing stack | Verified by frozen uv sync + 22 passing pytest |
| Frontend packages install with React 19/Vite 8/pnpm 12             | Verified by frozen install + typecheck + build |
| Existing Phase 1-A dependencies still pass their quality gates     | Verified by backend/frontend/E2E re-runs       |
| Keycloak 26.8.1 image exists for required Linux architectures      | Manifest verified                              |
| Keycloak runs with this Compose stack / realm imports              | **Not verified**                               |
| OIDC Authorization Code, JWT validation, JWKS rotation             | **Not implemented / not tested**               |
| Direct Access Grant isolation                                      | **Not implemented / not tested**               |
| Database role split and RLS                                        | **Not implemented / not tested**               |
| Dependency vulnerability audit                                     | **Not performed** (not claimed)                |
| Remote CI execution                                                | **Not performed**                              |

## 7. Unresolved Risks and Stage 2 Prerequisites

1. Host port 8080 is occupied by `stunnel.exe`; choose a Keycloak port or resolve ownership before
   starting Keycloak.
2. Keycloak must be added to Compose pinned by digest; its dedicated PostgreSQL 16 service and volume do
   not exist yet.
3. Existing `eaos` credentials are superuser/BYPASSRLS; `eaos_app` must be provisioned only in Stage 2
   after backup.
4. Local `.env`/secret generation and Keycloak realm provisioning remain unimplemented.
5. The OIDC libraries are unused; installation is not proof of functional or security acceptance.
6. The Python 3.14 default on the host is not compatible with backend dependency constraints; use uv.
7. pnpm's supply-chain policy is not a CVE audit. No vulnerability scan or SBOM was produced in Stage 1.
8. The Keycloak test realm must be enabled only in the test/CI profile; development/public SPA direct
   access grants remain disabled.
