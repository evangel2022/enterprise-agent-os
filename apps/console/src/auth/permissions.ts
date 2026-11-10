import { useMemo } from "react";

import type { TenantMembershipSummary } from "@eaos/api-client";

import { useTenantContext } from "../tenants/tenant-context";

/**
 * Mirrors backend/app/core/rbac.py. The API does not expose resolved
 * permissions, so the authenticated tenant membership role is the only
 * authoritative client input available today. The backend remains the final
 * authorization boundary.
 */
export type ConsolePermission =
  | "agent:read"
  | "agent:create"
  | "agent:update"
  | "agent:activate"
  | "agent:disable"
  | "agent:archive"
  | "agent:restore"
  | "agent:execute"
  | "audit:read"
  | "member:read"
  | "member:manage"
  | "tenant:settings:manage";

type TenantRole = TenantMembershipSummary["role"];

const ROLE_PERMISSIONS: Record<TenantRole, readonly ConsolePermission[]> = {
  owner: [
    "agent:read",
    "agent:create",
    "agent:update",
    "agent:activate",
    "agent:disable",
    "agent:archive",
    "agent:restore",
    "agent:execute",
    "audit:read",
    "member:read",
    "member:manage",
    "tenant:settings:manage",
  ],
  admin: [
    "agent:read",
    "agent:create",
    "agent:update",
    "agent:activate",
    "agent:disable",
    "agent:archive",
    "agent:restore",
    "agent:execute",
    "audit:read",
    "member:read",
    "member:manage",
  ],
  operator: ["agent:read", "agent:create", "agent:update", "agent:execute"],
  auditor: ["agent:read", "audit:read", "member:read"],
  viewer: ["agent:read"],
};

export function permissionsForRole(role: TenantRole | undefined): ReadonlySet<ConsolePermission> {
  return new Set(role ? ROLE_PERMISSIONS[role] : []);
}

export function hasPermission(
  role: TenantRole | undefined,
  permission: ConsolePermission,
): boolean {
  return permissionsForRole(role).has(permission);
}

export function usePermissions(): ReadonlySet<ConsolePermission> {
  const role = useTenantContext()?.tenant.role;
  return useMemo(() => permissionsForRole(role), [role]);
}
