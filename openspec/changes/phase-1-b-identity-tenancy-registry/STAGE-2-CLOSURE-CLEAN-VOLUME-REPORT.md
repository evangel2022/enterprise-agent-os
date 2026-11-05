# Stage 2 Closure — Clean-Volume Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Result:** **PASS**
- **Isolation:** separate Compose project `eaos-stage2-clean`, separate containers, networks, volumes,
  and ports. Existing development volumes were not deleted or renamed.

## 1. Clean Project and Ports

| Item                 | Value                                |
| -------------------- | ------------------------------------ |
| Compose project      | `eaos-stage2-clean`                  |
| Compose env file     | `.env.stage2-clean` (ignored by Git) |
| PostgreSQL host port | `15432`                              |
| Redis host port      | `16379`                              |
| OPA host port        | `18181`                              |
| Keycloak host port   | `18180`                              |
| API host port        | `18000`                              |
| Console host port    | `15173` (not started)                |
| Existing port 8080   | left to `stunnel.exe`                |

No existing `enterprise-agent-os_*` volume was targeted by the clean project.

## 2. Fresh Volumes

Created and retained:

- `eaos-stage2-clean_postgres-data`
- `eaos-stage2-clean_redis-data`
- `eaos-stage2-clean_keycloak-db-data`

Original volumes still present and untouched:

- `enterprise-agent-os_postgres-data` (created 2026-11-05T04:50:15Z)
- `enterprise-agent-os_redis-data` (created 2026-11-05T04:50:15Z)
- `enterprise-agent-os_keycloak-db-data` (created 2026-11-05T11:32:01Z)

Raw:

- [original-volumes.log](evidence/stage-2-closure/original-volumes.log)
- [original-volumes-after.log](evidence/stage-2-closure/original-volumes-after.log)
- [clean-volumes.log](evidence/stage-2-closure/clean-volumes.log)
- [clean-volumes-after.log](evidence/stage-2-closure/clean-volumes-after.log)

## 3. Fresh Database Initialization

Commands executed with the isolated project:

```powershell
docker compose --env-file .env.stage2-clean -p eaos-stage2-clean up -d --wait postgres redis opa
# host migration with isolated POSTGRES_PORT/credentials
uv run --directory backend alembic upgrade head
# role/grant bootstrap with EAOS_APP_PASSWORD from the isolated env
docker compose --env-file .env.stage2-clean -p eaos-stage2-clean exec -T postgres psql ...
```

Results:

| Check                                            | Result                      |
| ------------------------------------------------ | --------------------------- |
| PostgreSQL fresh volume initialized              | PASS                        |
| `eaos` database owner                            | PASS                        |
| Migrations ran as `eaos`                         | PASS                        |
| `0001` → `0002` → `0003`                         | PASS                        |
| Final Alembic head                               | `0003_oidc_pair_constraint` |
| `eaos_app` created                               | PASS                        |
| `eaos_app` non-superuser/no BYPASSRLS/no inherit | PASS                        |
| users table-level SELECT                         | false                       |
| approved users columns                           | readable                    |
| email                                            | denied                      |
| app session current_user/session_user            | `eaos_app/eaos_app`         |
| users row count                                  | 0                           |

Raw: [clean-volume-bootstrap.log](evidence/stage-2-closure/clean-volume-bootstrap.log),
[clean-app-db-tests.log](evidence/stage-2-closure/clean-app-db-tests.log).

## 4. Clean Keycloak

| Check                          | Result                                                   |
| ------------------------------ | -------------------------------------------------------- |
| Dedicated Keycloak DB          | `eaos-stage2-clean_keycloak-db-data`                     |
| Keycloak DB name/user          | `keycloak` / `keycloak`                                  |
| Keycloak DB host port          | none                                                     |
| Keycloak DB tables             | 101                                                      |
| Keycloak health                | healthy                                                  |
| Host port                      | 18180                                                    |
| Test overlay                   | `docker-compose.test.yml` only                           |
| Base topology imports no realm | PASS                                                     |
| Test realm discovery           | `http://localhost:18180/realms/enterprise-agent-os-test` |
| Test direct client             | Direct Grant enabled only here                           |
| Test SPA client                | Direct Grant disabled; password grant rejected           |
| Genuine test token             | issued with expected issuer/audience/subject             |

Raw:

- [clean-volume-keycloak.log](evidence/stage-2-closure/clean-volume-keycloak.log)
- [clean-volume-keycloak-tests.log](evidence/stage-2-closure/clean-volume-keycloak-tests.log)
- [clean-volume-keycloak-db.log](evidence/stage-2-closure/clean-volume-keycloak-db.log)

The initial clean test-user provisioning attempt exposed a PowerShell null-array bug; the script was
corrected to parse the Keycloak list response and use the creation `Location` ID. The corrected run
passed. The initial failure is retained in the evidence log, not hidden.

## 5. Clean API

| Check                                | Result                                              |
| ------------------------------------ | --------------------------------------------------- |
| API container                        | `eaos-stage2-clean-api-1`                           |
| API image                            | `eaos-stage2-clean-api:latest` (`sha256:ff373495…`) |
| API `POSTGRES_USER`                  | `eaos_app`                                          |
| API actual database identity         | `eaos_app` / `eaos_app` / `enterprise_agent_os`     |
| API liveness                         | HTTP 200                                            |
| API readiness                        | HTTP 200                                            |
| Alembic head after startup           | `0003_oidc_pair_constraint`                         |
| API logs contain migration execution | no                                                  |
| Existing API behavior                | read-only seed API available                        |

Raw: [clean-volume-api.log](evidence/stage-2-closure/clean-volume-api.log).

## 6. End State and Retention

The clean containers were stopped after verification. **The three clean volumes were retained**:

```text
eaos-stage2-clean_postgres-data
eaos-stage2-clean_redis-data
eaos-stage2-clean_keycloak-db-data
```

Recommended later cleanup, only after review:

```powershell
docker compose --env-file .env.stage2-clean -p eaos-stage2-clean down -v
```

This command was not executed. Original development volumes remain present and were not deleted.

Raw: [clean-container-stop.log](evidence/stage-2-closure/clean-container-stop.log).

## 7. Limitations

- The clean environment used the same host Docker daemon; isolation is Compose project/network/volume
  isolation, not a separate host.
- The clean Keycloak test user and test realm data remain in the retained clean volume.
- No production/CI clean deployment claim is made.
- The clean API is the same Phase 1-A read-only API, now using `eaos_app`.
