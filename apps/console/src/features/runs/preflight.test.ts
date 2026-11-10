import { describe, expect, it, vi } from "vitest";

import type { ApiClient, ExecutionRun, ExecutionRunListData } from "@eaos/api-client";

import { fetchFreshUnknownOutcomeCheck } from "./preflight";

function run(code: string): ExecutionRun {
  return {
    id: crypto.randomUUID(),
    tenant_id: "11111111-1111-4111-8111-111111111111",
    agent_id: "22222222-2222-4222-8222-222222222222",
    agent_revision: 1,
    actor_user_id: "33333333-3333-4333-8333-333333333333",
    request_id: "preflight",
    trace_id: "44444444-4444-4444-8444-444444444444",
    status: "failed",
    input: {},
    output: null,
    error: { code, message: "Failure" },
    created_at: "2026-11-08T12:00:00Z",
    started_at: "2026-11-08T12:00:00.1Z",
    completed_at: "2026-11-08T12:00:00.2Z",
  };
}

function page(
  items: ExecutionRun[],
  nextCursor: string | null = null,
): ExecutionRunListData {
  return {
    items,
    next_cursor: nextCursor,
    has_more: nextCursor !== null,
  };
}

describe("fresh unknown-outcome preflight", () => {
  it("checks page one and finds unknown", async () => {
    const listRuns = vi.fn().mockResolvedValue(
      page([run("execution_interrupted_outcome_unknown")]),
    );
    const result = await fetchFreshUnknownOutcomeCheck(
      { listRuns } as Pick<ApiClient, "listRuns">,
      "agent-1",
    );
    expect(result).toEqual({ status: "found", pagesChecked: 1 });
    expect(listRuns).toHaveBeenCalledTimes(1);
  });

  it("checks page two and finds unknown", async () => {
    const listRuns = vi
      .fn()
      .mockResolvedValueOnce(page([run("fixture_failure")], "cursor-2"))
      .mockResolvedValueOnce(page([run("execution_interrupted_outcome_unknown")]));
    const result = await fetchFreshUnknownOutcomeCheck(
      { listRuns } as Pick<ApiClient, "listRuns">,
      "agent-1",
    );
    expect(result).toEqual({ status: "found", pagesChecked: 2 });
    expect(listRuns.mock.calls[1]?.[0]).toMatchObject({ cursor: "cursor-2" });
  });

  it("returns not_found only after all clean pages", async () => {
    const listRuns = vi
      .fn()
      .mockResolvedValueOnce(
        page(
          [run("fixture_failure"), run("execution_interrupted_before_dispatch")],
          "cursor-2",
        ),
      )
      .mockResolvedValueOnce(page([run("another_failure")]));
    const result = await fetchFreshUnknownOutcomeCheck(
      { listRuns } as Pick<ApiClient, "listRuns">,
      "agent-1",
    );
    expect(result).toEqual({ status: "not_found", pagesChecked: 2 });
  });

  it("makes a fresh request on every check instead of reading a cached result", async () => {
    const listRuns = vi
      .fn()
      .mockResolvedValueOnce(page([]))
      .mockResolvedValueOnce(page([run("execution_interrupted_outcome_unknown")]));
    const api = { listRuns } as Pick<ApiClient, "listRuns">;

    const first = await fetchFreshUnknownOutcomeCheck(api, "agent-1");
    const second = await fetchFreshUnknownOutcomeCheck(api, "agent-1");

    expect(first.status).toBe("not_found");
    expect(second.status).toBe("found");
    expect(listRuns).toHaveBeenCalledTimes(2);
  });

  it("propagates a failure on a later page so the caller can fail closed", async () => {
    const listRuns = vi
      .fn()
      .mockResolvedValueOnce(page([run("fixture_failure")], "cursor-2"))
      .mockRejectedValueOnce(new Error("page two failed"));
    await expect(
      fetchFreshUnknownOutcomeCheck(
        { listRuns } as Pick<ApiClient, "listRuns">,
        "agent-1",
      ),
    ).rejects.toThrow("page two failed");
  });

  it("propagates network failure so the caller can fail closed", async () => {
    const listRuns = vi.fn().mockRejectedValue(new Error("network down"));
    await expect(
      fetchFreshUnknownOutcomeCheck(
        { listRuns } as Pick<ApiClient, "listRuns">,
        "agent-1",
      ),
    ).rejects.toThrow("network down");
  });

  it("returns incomplete for a cursor that does not advance", async () => {
    const listRuns = vi.fn().mockResolvedValue({
      items: [run("fixture_failure")],
      next_cursor: null,
      has_more: true,
    });
    const result = await fetchFreshUnknownOutcomeCheck(
      { listRuns } as Pick<ApiClient, "listRuns">,
      "agent-1",
    );
    expect(result).toEqual({ status: "incomplete", pagesChecked: 1 });
  });

  it("honors abort before a network request completes", async () => {
    const controller = new AbortController();
    controller.abort();
    const listRuns = vi.fn();
    await expect(
      fetchFreshUnknownOutcomeCheck(
        { listRuns } as Pick<ApiClient, "listRuns">,
        "agent-1",
        { signal: controller.signal },
      ),
    ).rejects.toMatchObject({ name: "AbortError" });
    expect(listRuns).not.toHaveBeenCalled();
  });

  it("does not continue to another page after context aborts", async () => {
    const controller = new AbortController();
    const listRuns = vi.fn().mockImplementation(() => {
      controller.abort();
      return Promise.resolve(page([run("fixture_failure")], "cursor-2"));
    });
    await expect(
      fetchFreshUnknownOutcomeCheck(
        { listRuns } as Pick<ApiClient, "listRuns">,
        "agent-1",
        { signal: controller.signal },
      ),
    ).rejects.toMatchObject({ name: "AbortError" });
    expect(listRuns).toHaveBeenCalledTimes(1);
  });
});
