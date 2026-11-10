# Design — Phase E.3-2.2 Fresh Execution Preflight Check

## Freshness boundary

`fetchFreshUnknownOutcomeCheck(api, agentId, {signal})` in
`apps/console/src/features/runs/preflight.ts` is a direct API loop:

```text
GET /api/v1/runs?agent_id=<id>&status=failed&page_size=100
GET ...&cursor=<next_cursor>
```

It never calls React Query and therefore cannot serve a cached result. It:

- reads every page until `has_more` is false;
- records any `execution_interrupted_outcome_unknown`;
- returns `incomplete` for `has_more` without a usable cursor;
- propagates network/schema failures to the caller;
- checks the AbortSignal before every page.

The result is `found`, `not_found`, or `incomplete`.

## Agent Detail integration

- `AgentDetailPage` keys its content by tenant ID and Agent ID. Changing either remounts the content,
  so old state cannot authorize the new context.
- A click creates an `AbortController`; unmount/context cleanup aborts it.
- An in-flight ref prevents duplicate preflight/execute requests before React state renders.
- The command, including a new `crypto.randomUUID()` Idempotency-Key, is created once at the click.
- FOUND stores the command and opens the existing risk confirmation; cancel discards it without API
  call; confirm sends exactly one execute with that key.
- INCOMPLETE and errors show the fail-closed message and do not execute.
- The Run execution button is disabled while preflight is checking.

## Tests

Direct preflight tests cover page 1/page 2 found, all-clean not_found, ordinary/before-dispatch,
network failure, cursor anomaly, abort-before and abort-between pages, and two successive fresh calls.
Component tests cover cached NOT_FOUND/cached FOUND bypass, fresh found, fresh not_found, incomplete,
cancel, confirm with key, and duplicate clicks.
