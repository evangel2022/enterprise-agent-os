import type { ApiClient } from "@eaos/api-client";

export type FreshUnknownOutcomeStatus = "found" | "not_found" | "incomplete";

export interface FreshUnknownOutcomeResult {
  status: FreshUnknownOutcomeStatus;
  pagesChecked: number;
}

/**
 * Performs a network-only Unknown Outcome check. It intentionally does not use a
 * React Query cache: every explicit execution must observe the latest failed runs.
 */
export async function fetchFreshUnknownOutcomeCheck(
  api: Pick<ApiClient, "listRuns">,
  agentId: string,
  options: { signal?: AbortSignal } = {},
): Promise<FreshUnknownOutcomeResult> {
  let cursor: string | null = null;
  let pagesChecked = 0;
  let found = false;
  const seenCursors = new Set<string>();

  while (true) {
    if (options.signal?.aborted) {
      throw new DOMException("The preflight check was aborted.", "AbortError");
    }
    const page = await api.listRuns(
      {
        agentId,
        status: "failed",
        cursor: cursor ?? undefined,
        pageSize: 100,
      },
      options.signal ? { signal: options.signal } : {},
    );
    pagesChecked += 1;
    if (
      page.items.some(
        (run) => run.error?.code === "execution_interrupted_outcome_unknown",
      )
    ) {
      found = true;
    }
    if (!page.has_more) {
      break;
    }
    if (!page.next_cursor || seenCursors.has(page.next_cursor)) {
      return { status: "incomplete", pagesChecked };
    }
    seenCursors.add(page.next_cursor);
    cursor = page.next_cursor;
  }

  return { status: found ? "found" : "not_found", pagesChecked };
}
