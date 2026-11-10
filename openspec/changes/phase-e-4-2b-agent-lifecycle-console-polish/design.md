# Design — Phase E.4-2B Agent Lifecycle Console Polish

## Permission model

The API returns tenant membership `role` through `/api/v1/me/tenants`. It does not expose a resolved
permission list. The Console therefore mirrors the existing formal backend mapping in
`backend/app/core/rbac.py` inside `apps/console/src/auth/permissions.ts`:

```text
owner: all
admin: agent read/create/update/activate/disable/archive/restore/execute, audit:read, member read/manage
operator: agent read/create/update/execute
auditor: agent read, audit:read, member:read
viewer: agent read
```

The backend remains the authorization boundary. Actions are rendered only when both status and the
projected permission allow them. Lifecycle Evidence is hidden when `audit:read` is absent. No role is
hardcoded in page components; all checks use `usePermissions()`.

This is `AVAILABLE_WITH_LIMITATION`: if a future permission projection diverges from backend RBAC,
the Console must be updated; the backend still enforces 403.

## Lifecycle evidence

- Detail fields show `created_by`, `updated_by`, and conditional `archived_by` UUIDs.
- Events show action, from/to, timestamp, revision, Actor User ID, and Request ID.
- Actor UUIDs are never presented as names.
- Agent Events are called Lifecycle Evidence; the UI explicitly says they are not a complete compliance
  audit log.
- Approval workflow, advanced policy binding, and compliance audit remain Deferred.

## Registry filters

`useAgentsQuery(filters)` sends:

```text
status, risk_level, agent_type
```

Query key is tenant-scoped and appends all three filter values when a filter is active. A filter change
creates a new infinite-query key, resetting cursor/page state. `getNextPageParam` and the same filter
closure preserve filters during Load More. Search remains a client-side refinement of the returned
server-filtered pages; no status/risk/type double filtering is performed.

## Demo content

The form already supports Name, Slug, Description/Business Purpose, Agent type, and Risk level. The
recommended Supplier Risk Review Agent is documentation only; no data is inserted.

## Verification

- Existing Agent tests plus new permission/evidence/filter tests.
- Copy regression checks.
- Typecheck, ESLint, production build.
- Existing authenticated Playwright lifecycle-adjacent flows.
- Strict OpenSpec validation.
