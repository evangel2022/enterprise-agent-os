import { describe, expect, it } from "vitest";

import {
  formatRate,
  formatRecentRunTime,
  formatShortWindowLabel,
  formatTrendDate,
  formatTrendTick,
  shortId,
} from "./presentation";

describe("operations presentation", () => {
  it("formats rates without turning unavailable into zero", () => {
    expect(formatRate(null)).toBe("—");
    expect(formatRate(0)).toBe("0.0%");
    expect(formatRate(0.4567)).toBe("45.7%");
  });

  it("formats window and trend labels in UTC", () => {
    expect(formatShortWindowLabel("7d")).toBe("7 Days");
    expect(formatShortWindowLabel("30d")).toBe("30 Days");
    expect(formatTrendTick("2026-11-09")).toBe("Nov 9");
    expect(formatTrendDate("2026-11-09")).toBe("Mon, Nov 9, 2026");
    expect(formatRecentRunTime("2026-11-09T12:00:00Z")).toMatch(/Nov 9/);
  });

  it("shortens long identifiers", () => {
    expect(shortId("1234567890abcdef")).toBe("12345678");
    expect(shortId("short")).toBe("short");
  });
});
