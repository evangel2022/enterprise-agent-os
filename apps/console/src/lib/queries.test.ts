import { describe, expect, it } from "vitest";

import type { ExecutionRun, ExecutionRunListData } from "@eaos/api-client";

import {
  classifyUnknownOutcomeCheck,
  hasUnknownOutcomeInPages,
  queryKeys,
} from "./queries";

function run(errorCode: string | null): ExecutionRun {
  return {
    id: crypto.randomUUID(),
    tenant_id: "11111111-1111-4111-8111-111111111111",
    agent_id: "22222222-2222-4222-8222-222222222222",
    agent_revision: 1,
    actor_user_id: "33333333-3333-4333-8333-333333333333",
    request_id: "request-check",
    trace_id: "44444444-4444-4444-8444-444444444444",
    status: "failed",
    input: {},
    output: null,
    error: errorCode ? { code: errorCode, message: "Failure" } : null,
    created_at: "2026-11-08T12:00:00Z",
    started_at: "2026-11-08T12:00:00.1Z",
    completed_at: "2026-11-08T12:00:00.2Z",
  };
}

function page(
  items: ExecutionRun[],
  hasMore = false,
  nextCursor: string | null = null,
): ExecutionRunListData {
  return { items, next_cursor: nextCursor, has_more: hasMore };
}

const idle = {
  isError: false,
  isPending: false,
  isFetching: false,
  hasNextPage: false,
};

describe("unknown outcome pagination check", () => {
  it("finds unknown outcome on page one", () => {
    const pages = [page([run("execution_interrupted_outcome_unknown")])];
    expect(hasUnknownOutcomeInPages(pages)).toBe(true);
    expect(classifyUnknownOutcomeCheck({ ...idle, pages })).toBe("found");
  });

  it("finds unknown outcome on page two after a clean page one", () => {
    const pages = [
      page([run("fixture_failure")], true, "cursor-2"),
      page([run("execution_interrupted_outcome_unknown")]),
    ];
    expect(classifyUnknownOutcomeCheck({ ...idle, pages })).toBe("found");
  });

  it("returns not_found only after all pages are clean", () => {
    const pages = [
      page([run("fixture_failure"), run("execution_interrupted_before_dispatch")]),
      page([run("another_failure")]),
    ];
    expect(classifyUnknownOutcomeCheck({ ...idle, pages })).toBe("not_found");
  });

  it("does not classify ordinary failure or before-dispatch interruption as unknown", () => {
    expect(
      classifyUnknownOutcomeCheck({
        ...idle,
        pages: [
          page([
            run("fixture_failure"),
            run("execution_interrupted_before_dispatch"),
          ]),
        ],
      }),
    ).toBe("not_found");
  });

  it("returns incomplete on a page failure", () => {
    expect(
      classifyUnknownOutcomeCheck({
        ...idle,
        pages: [page([run("fixture_failure")])],
        isError: true,
      }),
    ).toBe("incomplete");
  });

  it("returns incomplete when a page claims more data without a cursor", () => {
    expect(
      classifyUnknownOutcomeCheck({
        ...idle,
        pages: [page([run("fixture_failure")], true, null)],
      }),
    ).toBe("incomplete");
  });

  it("returns checking while any page or next-page request is incomplete", () => {
    const pages = [page([run("fixture_failure")], true, "cursor-2")];
    expect(classifyUnknownOutcomeCheck({ ...idle, pages, hasNextPage: true })).toBe(
      "checking",
    );
    expect(classifyUnknownOutcomeCheck({ ...idle, pages, isFetching: true })).toBe(
      "checking",
    );
    expect(classifyUnknownOutcomeCheck({ ...idle, pages: [], isPending: true })).toBe(
      "checking",
    );
  });

  it("isolates the check query by tenant and Agent", () => {
    expect(queryKeys.unknownOutcomeCheck("tenant-a", "agent-a")).not.toEqual(
      queryKeys.unknownOutcomeCheck("tenant-b", "agent-a"),
    );
    expect(queryKeys.unknownOutcomeCheck("tenant-a", "agent-a")).not.toEqual(
      queryKeys.unknownOutcomeCheck("tenant-a", "agent-b"),
    );
  });
});
