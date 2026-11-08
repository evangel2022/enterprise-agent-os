# ADR-0015: Python 3.13.17 Migration Runtime Security Exception

- **Status:** Accepted — **expires 2026-12-31**
- **Date:** 2026-11-06
- **Owner:** CTO
- **Phase:** 1-B, Stage 6.0-H2-R2B-2B-6C
- **Related:** [ADR-0014](0014-runtime-credential-separation.md), OpenSpec
  `phase-1-b-identity-tenancy-registry`

## Context

The repository now targets Python `>=3.13,<3.14`. The project migration is validated against a local
CPython 3.13.15 executable, but no production runtime has been installed.

The final candidate assessment selected **CPython 3.13.17** Windows x64 as the best available balance:

- 3.13.17 is the last 3.13 release with official Windows installers.
- 3.13.18 is security-only/source-only and cannot be built with the current toolchain.
- 3.14.10 is current and signed, but `asyncpg==0.30.0` and `pydantic-core==2.33.2` have no CPython
  3.14 Windows x64 wheels; a 3.14 move requires dependency upgrades and a separate migration.

The exception is limited to the future machine-wide migration runtime; it does not assert that the
runtime, network isolation, or ACLs have been installed or tested.

## Decision

Permit a future, separately authorized deployment of **CPython 3.13.17** as the dedicated migration
runtime under the following controls, until the exception expires.

## Missing 3.13.18 fixes

3.13.17 contains the pip/certifi workaround for the eMudhra incident, but not the 3.13.18 fixes:

- CVE-2026-115557 — `ssl` module-level distrust of compromised eMudhra intermediate CA keys;
- CVE-2026-77214 / CVE-2026-102633 — bundled Expat 2.9.0;
- CVE-2024-3220 — no default `mimetypes.knownfiles` on Windows;
- CVE-2026-114583 — tarfile link replacement;
- header-folding, TemporaryDirectory cleanup race, and cookie-version fixes.

**Updating pip/certifi does not replace the 3.13.18 `ssl` module fix.** It reduces the CA exposure but
does not make 3.13.17 equivalent to 3.13.18.

## Mandatory controls

The exception is conditional on all of the following:

1. **No public internet egress** from the migration runtime. Only the approved database endpoint is
   reachable; no package index, browser, arbitrary HTTP, or external service access.
2. **Database-only network allowlist** at the host/service boundary; not merely a comment or
   application-level convention.
3. **No runtime package installation**; dependencies are preinstalled from the locked manifest.
   `pip`, `uv`, and package caches are not used in production migration runs.
4. **No untrusted XML, tar/archive, user-upload, or mimetypes processing** in the migration runtime.
   The process only initializes Alembic and applies reviewed migrations.
5. **Dedicated non-administrator migration identity** (`eaos-migrate`), disabled except during an
   approved migration window.
6. **Read-only runtime**: Program Files Python/venv/migration code/dependencies are read/execute-only
   to `eaos-migrate`; no write/delete/ACL/owner rights.
7. **Protected credential ACL**: only `eaos-migrate` can read the protected migration credential;
   `eaos-api`, Users, and Authenticated Users cannot.
8. **Controlled TEMP**: `TEMP/TMP` point to a dedicated migration temp directory; no credential or API
   config is placed there; `PYTHONDONTWRITEBYTECODE=1` and `PYTHONNOUSERSITE=1`.
9. **No production migration without a separate authorization** and reviewed migration revision.
10. **No claim of enforcement** until network isolation and ACLs are independently tested with the
    real identity.

## Expiry and re-evaluation

- **Expiry: 2026-12-31.**
- The exception is revoked automatically on expiry unless the CTO renews it in writing.
- Re-evaluate immediately if:
  - a 3.13.18+ binary installer is published;
  - a critical 3.13.18+ security issue affects this workload;
  - the 3.14 dependency program becomes viable;
  - network isolation or ACL controls fail;
  - a migration runtime compromise or credential exposure is suspected.
- Renewal must include updated vulnerability analysis and evidence that the controls still hold.

## Future path

A Python 3.14 program is required before the next platform refresh:

- upgrade `asyncpg` and `pydantic`/`pydantic-core` to cp314-capable versions;
- re-lock and re-test;
- update CI/Ruff/docs;
- install the official 3.14.x installer with current security patches.

This ADR does not authorize installation, ACL changes, account enablement, or network policy changes.

## Amendment — 2026-11-07: Python 3.13.18 ECR Test Runner Risk Acceptance

**Status of this amendment:** Accepted by CTO, limited to the disposable Test Runner; expires
**2026-12-31**.

This amendment is additive. It preserves the original 2026-11-06 CPython 3.13.17 production migration
runtime decision above. It does **not** replace, broaden, or convert that production decision to
3.13.18.

### Authorized candidate

```text
Repository: public.ecr.aws/docker/library/python
Tag:        3.13.18-slim-bookworm
Platform:   linux/amd64
Digest:     sha256:f3dac913ab53b78c64f26d5518fcd7043d5a1a46522d6a493b598c3ed12f62a6
```

The floating tag is not an execution identity. Any future execution must use the digest above.

### Scope

This amendment approves **only** a future, separately authorized, isolated and disposable Linux Test
Runner. It does **not** approve:

- production runtime use;
- a general-purpose development image;
- unrestricted Docker use;
- image pull/build/run under this documentation phase;
- PostgreSQL/Alembic execution, wheel download, or R3-F2/P2.

### Evidence accepted

- Current `docker-library/official-images` master includes `3.13.18-slim-bookworm` with `GitCommit
152874b138f0b1c4699fbdcb52b174608cfbfff5`, directory `3.13/slim-bookworm`, and amd64.
- The Dockerfile at that commit declares `PYTHON_VERSION=3.13.18`,
  `PYTHON_SHA256=abb0102e...`, Debian bookworm slim, and GPG key `7169...`; the ECR config matches.
- The ECR amd64 manifest is `sha256:f3dac913...`; its SLSA in-toto subject/content digest binds to
  that exact manifest.

### Remaining risks and unverified claims

- Docker Hub official manifest digest comparison: **NOT VERIFIED**.
- ECR signature, signer identity, issuer, subject certificate, certificate chain, transparency log,
  and trusted root: **NOT VERIFIED**.
- `doijanky` publisher identity: **NOT VERIFIED**.
- SLSA subject/content digest binding is verified from P1-R3 evidence, but this is **not**
  cryptographic signature verification.
- Shell, pip, CA, and non-root runtime behavior: **NOT VERIFIED** (image was not pulled/run).
- Linux offline wheel availability remains a separate P2 prerequisite.
- Python 3.13.18 is a source-only Python release; the official Docker image is Docker Library's
  source-built container, not a PSF Windows binary.

The image must not be described as fully signature-verified or fully trusted.

### Mandatory controls

1. Disposable test environment only; never production.
2. No production credentials, protected environment files, or production database access.
3. No Docker socket mount.
4. No external network access from the Test Runner.
5. No sensitive host directory mounts.
6. Dedicated disposable Docker network and volume.
7. Synthetic database credentials only.
8. Pin the exact amd64 digest above; never execute a floating tag.
9. Record image digest and test-run provenance in the execution report.
10. Reassess no later than **2026-12-31**.

### Relation to the original decision

- The original **production migration runtime** exception remains **CPython 3.13.17**, with its
  original controls and 2026-12-31 expiry.
- The **test-runner** baseline under this amendment is **CPython 3.13.18 ECR digest** as above.
- For the isolated test-runner baseline only, this amendment supersedes the 3.13.17 image-prerequisite
  wording in ADR-0016; ADR-0016's harness design and production-migration distinction remain intact.
- A future production 3.13.18 decision requires a separate CTO decision and is not authorized here.
