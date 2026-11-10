import { describe, expect, it } from "vitest";

import { hasPermission, permissionsForRole } from "./permissions";

describe("console permission projection", () => {
  it("mirrors the backend owner/admin lifecycle and audit capabilities", () => {
    for (const role of ["owner", "admin"] as const) {
      const permissions = permissionsForRole(role);
      expect(permissions.has("agent:create")).toBe(true);
      expect(permissions.has("agent:update")).toBe(true);
      expect(permissions.has("agent:activate")).toBe(true);
      expect(permissions.has("agent:disable")).toBe(true);
      expect(permissions.has("agent:archive")).toBe(true);
      expect(permissions.has("agent:restore")).toBe(true);
      expect(permissions.has("agent:execute")).toBe(true);
      expect(permissions.has("audit:read")).toBe(true);
    }
  });

  it("keeps operator execution and creation but omits lifecycle and audit", () => {
    const permissions = permissionsForRole("operator");
    expect(permissions.has("agent:create")).toBe(true);
    expect(permissions.has("agent:update")).toBe(true);
    expect(permissions.has("agent:execute")).toBe(true);
    expect(permissions.has("agent:activate")).toBe(false);
    expect(permissions.has("agent:disable")).toBe(false);
    expect(permissions.has("agent:archive")).toBe(false);
    expect(permissions.has("agent:restore")).toBe(false);
    expect(permissions.has("audit:read")).toBe(false);
  });

  it("keeps auditor read-only with audit access and viewer read-only without audit", () => {
    const auditor = permissionsForRole("auditor");
    expect(auditor.has("agent:read")).toBe(true);
    expect(auditor.has("audit:read")).toBe(true);
    expect(auditor.has("agent:execute")).toBe(false);
    expect(auditor.has("agent:update")).toBe(false);

    const viewer = permissionsForRole("viewer");
    expect(viewer.has("agent:read")).toBe(true);
    expect(viewer.has("audit:read")).toBe(false);
    expect(viewer.has("agent:execute")).toBe(false);
    expect(viewer.has("agent:create")).toBe(false);
  });

  it("fails closed for missing roles and unknown permissions", () => {
    expect(permissionsForRole(undefined).size).toBe(0);
    expect(hasPermission(undefined, "agent:read")).toBe(false);
    expect(hasPermission("viewer", "agent:activate")).toBe(false);
  });
});
