import { describe, expect, it } from "vitest";

import {
  createExecutionCommand,
  createIdempotencyKey,
} from "./presentation";

describe("Run execution idempotency policy", () => {
  it("creates a fresh key for each explicit execution command", () => {
    const first = createExecutionCommand("first");
    const second = createExecutionCommand("second");

    expect(first.idempotencyKey).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
    );
    expect(second.idempotencyKey).not.toBe(first.idempotencyKey);
    expect(createIdempotencyKey()).not.toBe(first.idempotencyKey);
  });
});
