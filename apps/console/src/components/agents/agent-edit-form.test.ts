import { describe, expect, it } from "vitest";

import { agentEditSchema } from "./agent-edit-form";

const valid = {
  name: "Updated Agent",
  description: "Updated description",
  agent_type: "workflow" as const,
  risk_level: "high" as const,
  config: '{"schema_version":1,"tags":["updated"]}',
};

describe("Agent edit schema", () => {
  it("accepts fields supported by AgentUpdateRequest", () => {
    expect(agentEditSchema.safeParse(valid).success).toBe(true);
  });

  it("rejects an empty name and invalid config JSON", () => {
    expect(agentEditSchema.safeParse({ ...valid, name: " " }).success).toBe(false);
    expect(agentEditSchema.safeParse({ ...valid, config: "[]" }).success).toBe(false);
  });
});
