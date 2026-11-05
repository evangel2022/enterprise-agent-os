# Phase 1-A Design

## Summary

Phase 1-A is a foundation slice, not a miniature version of the finished governance platform. The
design optimizes for a clear security boundary, truthful UI, and a coherent path to Phase 1-B.

## Architecture decisions

See `docs/ADR/0001` through `0006`.

Key choices:

- `backend/app` owns FastAPI implementation; `apps/api` is a deployment wrapper.
- TypeScript packages share source through pnpm workspace exports.
- Server data flows through TanStack Query and a Zod-validated client.
- Only three tenancy tables are created.
- Agents use a validated, read-only seed manifest served by the real API.
- Readiness returns 503 with safe per-dependency details.
- No tenant-scoped API exists before authentication.

## API surface

```text
GET /api/v1/health
GET /api/v1/health/ready
GET /api/v1/agents?status=&risk=&search=
GET /api/v1/agents/{agent_id}
```

All responses use the envelopes defined in `backend/app/schemas/common.py`.

## Data lifecycle

1. Alembic applies the tenancy schema and RLS policy.
2. The API creates an async engine and a startup-validated agent seed catalog.
3. Readiness constructs short-lived Redis/OPA clients and runs bounded probes.
4. The browser queries health and seed agents; no writes are offered.
5. Browser preferences remain in localStorage; business state is never stored there.

## Security design

- No identity is inferred from headers.
- A tenant context type is reserved but unused by HTTP routes.
- The seed catalog contains no credentials or executable content.
- Error envelopes avoid raw SQL, exception messages, and validation input.
- API and Console ports bind to loopback in the container topology.
- Nginx sets CSP, frame denial, MIME sniffing prevention, and a no-referrer policy.
- The `.env` secret is generated locally and ignored.

## UX design

- Light canvas, white cards, hairline borders, subtle depth.
- Blue is reserved for primary action and active navigation.
- Status color is semantic, not decorative.
- Data density is moderate: clear headings, concise labels, table overflow on small screens.
- Read-only affordances are disabled rather than producing a fake success action.
- Placeholder pages are informative, visible, and uncluttered.

## Failure behavior

| Failure               | UI                                                 | API                                         |
| --------------------- | -------------------------------------------------- | ------------------------------------------- |
| API unavailable       | Error state with request ID where available, retry | Network/5xx error                           |
| One dependency down   | Degraded readiness with per-probe status           | 503, `dependencies_not_ready`               |
| Invalid filter        | Inline validation message                          | 422 validation envelope                     |
| Unknown agent         | Not-found detail with return link                  | 404 structured envelope                     |
| Invalid data contract | Error state, no partial render                     | Test catches; client `invalid_api_response` |

## Testing strategy

- pytest covers contract, error normalization, probes shape, seed reads, repositories, and tenancy.
- Vitest covers pure state rules, typed client behavior, interactive page state, and shared states.
- Playwright executes real browser journeys against real Vite/Uvicorn and real Docker dependencies.
- Live database inspection verifies migration output and RLS metadata.
- Screenshots are produced from actual pages, not design mockups.
