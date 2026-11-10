import { describe, expect, it } from "vitest";

import {
  agentFilterSchema,
  emptyAgentFilters,
  filterAgents,
  readAgentFilters,
  statusCounts,
  writeAgentFilters,
} from "./agent-filters";
import { fixtureAgents } from "../../test/fixtures";

describe("agent filters", () => {
  it("filters by Agent state and risk", () => {
    const result = filterAgents(fixtureAgents, {
      ...emptyAgentFilters,
      status: "draft",
      risk: "high",
    });

    expect(result.map((agent) => agent.id)).toEqual(["22222222-2222-4222-8222-222222222222"]);
  });

  it("searches names, slugs, descriptions, and Agent types without case sensitivity", () => {
    expect(
      filterAgents(fixtureAgents, { ...emptyAgentFilters, search: "SUPPORT" }).map(
        (agent) => agent.id,
      ),
    ).toEqual(["11111111-1111-4111-8111-111111111111"]);
    expect(
      filterAgents(fixtureAgents, { ...emptyAgentFilters, search: "workflow" }).map(
        (agent) => agent.id,
      ),
    ).toEqual(["22222222-2222-4222-8222-222222222222"]);
  });

  it("round-trips the URL query state and ignores unknown values", () => {
    const params = writeAgentFilters({
      search: "  invoice  ",
      status: "draft",
      risk: "high",
      agentType: "workflow",
    });
    expect(params.toString()).toBe("q=invoice&status=draft&risk=high&type=workflow");
    expect(readAgentFilters(params)).toEqual({
      search: "invoice",
      status: "draft",
      risk: "high",
      agentType: "workflow",
    });

    const unsafe = new URLSearchParams("q=test&status=admin&risk=extreme&type=unknown");
    expect(readAgentFilters(unsafe)).toEqual({
      search: "test",
      status: "all",
      risk: "all",
      agentType: "all",
    });
  });

  it("counts the current API Agent states", () => {
    expect(statusCounts(fixtureAgents)).toEqual({
      active: 1,
      draft: 1,
      disabled: 0,
      archived: 0,
    });
  });

  it("rejects overlong search input at the form boundary", () => {
    const result = agentFilterSchema.safeParse({
      search: "x".repeat(81),
      status: "all",
      risk: "all",
      agentType: "all",
    });
    expect(result.success).toBe(false);
  });
});
