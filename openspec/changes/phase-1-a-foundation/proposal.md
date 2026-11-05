# Change Proposal — Phase 1-A Foundation

**Change ID:** `phase-1-a-foundation`  
**Date:** 2026-11-05  
**Status:** Implemented and verified

## Why

Enterprise Agent OS needs a credible private-cloud governance foundation before higher-risk capability
work begins. The Console and API must demonstrate the intended architecture, visual language, security
boundaries, and engineering quality without pretending to have authentication, runtime, MCP, policy,
approval, or audit features that do not exist.

## What changes

- Create the pnpm/uv monorepo with shared UI and API client packages.
- Add a fully typed React 19 Console with Overview, read-only Agents, read-only Agent Detail, Settings,
  and honest placeholder modules.
- Add FastAPI with uniform envelopes, settings, request context, health probes, tenancy repositories,
  async SQLAlchemy, and Alembic.
- Create only `tenants`, `users`, and `tenant_memberships`, with reserved membership RLS.
- Serve a validated read-only agent seed manifest as a temporary Phase 1-A API projection.
- Add PostgreSQL/Redis/OPA Compose services, API/Console container profiles, and a local Nginx proxy.
- Add pytest, Vitest, Playwright, lint/format/type-check, CI, docs, ADRs, and PowerShell commands.

## Impact

### User-visible

- A working Console at localhost with live readiness and interactive seed data exploration.
- Explicit not-implemented states for governance modules.
- Clear disclosure that authentication and production controls do not exist.

### Developer-visible

- Defined boundaries between apps, packages, backend, infrastructure, and docs.
- Locked dependencies and a repeatable local development loop.
- Real-stack E2E and verification evidence.

### Security

- No default identity or admin path.
- No committed secrets.
- Real readiness and request correlation.
- RLS policy reserved, with its non-enforcement in the local superuser setup documented.

## Risks and mitigations

| Risk                                    | Mitigation                                                                       |
| --------------------------------------- | -------------------------------------------------------------------------------- |
| Seed data mistaken for live agents      | API source/read-only flags, UI badges and notices, docs, no execution controls   |
| RLS mistaken for enforced tenancy       | Explicit ADR and README limitation; no public tenant routes                      |
| Dependency version incompatibility      | Locked verified frontend/backend versions; actual CI and local runs              |
| Docker Hub unreachable in some networks | Documented registry-mirror troubleshooting; health must be real, never simulated |
| Scope creep into Phase 1-B              | Visible placeholder pages and explicit non-goals                                 |

## Rollback

This is additive repository work. In a real deployment, revert Compose images/services, stop the API
and Console containers, and downgrade Alembic one revision to remove the three tenancy tables. No
existing data was migrated or deleted by this phase on a fresh database.

## Success criteria

See `openspec/specs/phase-1-a-foundation/spec.md` R1–R9 and `docs/VERIFICATION.md`.
