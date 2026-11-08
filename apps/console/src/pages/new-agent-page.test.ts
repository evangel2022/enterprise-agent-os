import { describe, expect, it } from "vitest";

import { createAgentSchema } from "./new-agent-page";

const valid = {
  slug: "customer-support-triage",
  name: "Customer Support Triage",
  description: "Classifies support requests.",
  agent_type: "assistant" as const,
  risk_level: "medium" as const,
  config: '{"schema_version":1,"tags":["support"]}',
};

describe("new Agent form schema", () => {
  it("accepts a valid create payload", () => {
    expect(createAgentSchema.safeParse(valid).success).toBe(true);
  });

  it("rejects an invalid slug and non-object config", () => {
    expect(createAgentSchema.safeParse({ ...valid, slug: "Invalid Slug" }).success).toBe(false);
    expect(createAgentSchema.safeParse({ ...valid, config: "not-json" }).success).toBe(false);
  });
});
