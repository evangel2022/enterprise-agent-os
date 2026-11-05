import { describe, expect, it } from "vitest";

import {
  agentFilterSchema,
  countDeclaredTools,
  emptyAgentFilters,
  filterAgents,
  readAgentFilters,
  statusCounts,
  writeAgentFilters,
} from "./agent-filters";
import { fixtureAgents } from "../../test/fixtures";

describe("agent filters", () => {
  it("filters by reference state and risk", () => {
    const result = filterAgents(fixtureAgents, {
      ...emptyAgentFilters,
      status: "pilot",
      risk: "high",
    });

    expect(result.map((agent) => agent.id)).toEqual(["invoice-reconciliation"]);
  });

  it("searches names, owners, tags, and declared tools without case sensitivity", () => {
    expect(
      filterAgents(fixtureAgents, { ...emptyAgentFilters, search: "HELP-CENTER" }).map(
        (agent) => agent.id,
      ),
    ).toEqual(["customer-support-triage"]);
    expect(
      filterAgents(fixtureAgents, { ...emptyAgentFilters, search: "finance operations" }).map(
        (agent) => agent.id,
      ),
    ).toEqual(["invoice-reconciliation"]);
  });

  it("round-trips the URL query state and ignores unknown values", () => {
    const params = writeAgentFilters({
      search: "  invoice  ",
      status: "pilot",
      risk: "high",
    });
    expect(params.toString()).toBe("q=invoice&status=pilot&risk=high");
    expect(readAgentFilters(params)).toEqual({
      search: "invoice",
      status: "pilot",
      risk: "high",
    });

    const unsafe = new URLSearchParams("q=test&status=admin&risk=extreme");
    expect(readAgentFilters(unsafe)).toEqual({
      search: "test",
      status: "all",
      risk: "all",
    });
  });

  it("counts reference states and declared tools", () => {
    expect(statusCounts(fixtureAgents)).toEqual({
      active: 1,
      pilot: 1,
      review: 0,
      draft: 0,
    });
    expect(countDeclaredTools(fixtureAgents)).toBe(3);
  });

  it("rejects overlong search input at the form boundary", () => {
    const result = agentFilterSchema.safeParse({
      search: "x".repeat(81),
      status: "all",
      risk: "all",
    });
    expect(result.success).toBe(false);
  });
});
