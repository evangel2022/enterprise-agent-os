# ADR-0004: Read-only seed inventory instead of an agents table

- **Status:** Accepted (temporary Phase 1-A boundary)
- **Date:** 2026-11-05
- **Phase:** 1-A

## Context

Two requirements conflict:

1. Agents and Agent Detail must have basic real interactions.
2. The initial database may create only `tenants`, `users`, and `tenant_memberships`.

Using frontend mock objects would violate the no-mock rule. Adding an `agents` table would violate the
database-scope constraint. Rendering only empty states would not satisfy the interaction requirement.

## Decision

Create a version-controlled, backend-owned read-only seed manifest at
`backend/app/data/agents.json` and validate it with Pydantic at API startup. Expose it via real
endpoints:

- `GET /api/v1/agents` with optional server-side filters.
- `GET /api/v1/agents/{agent_id}`.

Every record carries `source: "seed"` and `read_only: true`; list/detail responses carry a notice. The
Console visibly labels the inventory as read-only and seed-based. Search, filters, detail navigation,
tabs, copy ID, and retry are real interactions. Create/edit/run/lifecycle actions are disabled with
explanations.

The database still contains exactly the three tenancy tables. No seed records are presented as
persisted or running agents.

## Consequences

**Positive**

- Obeys the database restriction.
- Avoids browser mocks and fabricated server state.
- Demonstrates typed API → service → client → UI flow end to end.
- Provides a clean seam for a Phase 1-B repository implementation and migration.

**Negative**

- Agents are not mutable, persistent, or multi-tenant.
- Seed data must be removed/replaced when the registry lands.
- Two sources of truth (tenancy DB and seed file) exist temporarily.

## Alternatives considered

- Add an `agents` table in Phase 1-A: rejected for scope.
- Browser-local sample data: rejected as a mock masquerading as functionality.
- Empty-only pages: rejected as not meeting the interaction requirement.

## Exit criteria for Phase 1-B

Implement the persistent agent registry, authenticated tenant scoping, lifecycle transitions, and
replace seed endpoints/data completely. Then delete the temporary seed labels and this ADR's
limitation from product surfaces.
