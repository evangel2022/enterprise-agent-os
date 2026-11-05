# Stage 2 Closure — API Build Report

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Result:** **PASS**
- **Scope:** API image rebuild only; no application authentication feature was added.

## 1. Original Blocker

Two API builds were attempted before this closure:

- first build: stalled in `uv sync` on large wheels from `files.pythonhosted.org`;
- second build: stalled again; `pydantic-core` eventually downloaded after 678 seconds, but the remaining
  large packages did not progress.

The blocker was a package-download throughput problem, not an application failure. The original logs are
retained in:

- `evidence/stage-2/api-runtime-role.log`
- `evidence/stage-2/api-build-retry.log`

The exact CDN artifact URL returned HTTP 200/metadata, but a host GET was only about 30 KB/s and
timed out after downloading 1.8 MB of a 4.7 MB wheel. A trusted accessible PyPI mirror delivered the
same artifact at about 14.7 MB/s in Docker.

## 2. Build Strategy

The existing frozen `backend/uv.lock` remains the source of truth:

1. Dockerfile accepts a non-secret `PYPI_INDEX_URL` build argument.
2. `uv export --frozen --no-dev` exports the exact locked requirements and hashes.
3. `pip install --require-hashes --index-url "$PYPI_INDEX_URL"` installs those exact artifacts.
4. Dockerfile `uv==0.12.3` is also fetched through the configured index.
5. No dependency version was changed, upgraded, or unpinned.
6. No TLS verification was disabled; no unapproved package source was used.

For this local build, `.env` contained:

```text
PYPI_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
```

`docker compose` passes that as the API build arg. The default remains the official
`https://pypi.org/simple`.

The implementation is in `apps/api/Dockerfile` and the `api.build.args` Compose block.

## 3. Build Result

| Item               | Actual                                                                                                    |
| ------------------ | --------------------------------------------------------------------------------------------------------- |
| Command            | `docker compose --profile app build --progress=plain api`                                                 |
| Exit code          | 0                                                                                                         |
| Image tag          | `enterprise-agent-os-api:latest`                                                                          |
| Image ID           | `sha256:4c6e3293381019dd58bd1714ef08356da9d700da09ba6c648b320c536699867e`                                 |
| Created            | `2026-11-05T12:26:06.905637285Z`                                                                          |
| Platform           | linux/amd64                                                                                               |
| Clean-volume image | `eaos-stage2-clean-api:latest`, `sha256:ff373495317357f0c424be267381f88aa73db3f10eb0b6c41363b50f97d115d6` |

Raw:

- [api-build-final.log](evidence/stage-2-closure/api-build-final.log)
- [api-image-inspect-final.log](evidence/stage-2-closure/api-image-inspect-final.log)

## 4. Image Contents and Entrypoint

Checked by running commands **inside the image**, not by reading only host files:

- `/entrypoint.sh` starts `uvicorn` directly; it contains no Alembic invocation.
- `/app/app/main.py` host/image SHA-256 match:
  `f497964991ff6bf5dcd9ed38ba6c9138a736dec5f05459eb643fb55f6201bd3f`.
- `/app/app/domain/models.py` host/image SHA-256 match:
  `4c6d5ea9ef53130d9057616ff1247250a8f64f31a63a1f3f9971024c01bbd401`.
- `/app/migrations/versions/20261105_0003_oidc_pair_constraint.py` host/image SHA-256 match:
  `602569ed2903919f89f8434e805f4da7115646fc56cab6dfdd120bef4a8f8ce7`.
- Image reports `cryptography==50.0.2`, `pyjwt==2.15.1`, FastAPI 0.116.1, SQLAlchemy 2.0.41,
  Uvicorn 0.35.0.
- Image contains no `.env`; build args are non-secret.
- The image still contains the Alembic executable as a migration tool, but the entrypoint never invokes
  it. The runtime `eaos_app` role cannot read `alembic_version`; an attempted `alembic current` in the
  API container failed with permission denied.

Raw:

- [api-image-inspection.log](evidence/stage-2-closure/api-image-inspection.log)
- [api-image-inspection-final.log](evidence/stage-2-closure/api-image-inspection-final.log)
- [api-image-source-hashes-final.log](evidence/stage-2-closure/api-image-source-hashes-final.log)

## 5. Verification Boundary

- The image was built locally on this host; no remote CI build was run.
- The mirror is a trusted external build input, not a runtime credential.
- The final image includes the source and migrations present at the final rebuild, including `0003`.
- No OIDC/JWT implementation is present in this stage.
