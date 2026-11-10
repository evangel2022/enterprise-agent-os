import { Building2, Cloud, LockKeyhole, Menu, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "react-oidc-context";
import { useLocation } from "react-router-dom";

import {
  Button,
  Separator,
  StatusBadge,
  Tooltip,
  TooltipContent,
  TooltipTrigger,
  cn,
} from "@eaos/ui";

import { UserMenu } from "../auth/user-menu";
import { useLivenessQuery, useReadinessQuery } from "../../lib/queries";
import { formatLatency } from "../../lib/format";
import { clearTenantSelection, useTenantContext } from "../../tenants/tenant-context";
import { pageTitles } from "./navigation";

interface TopbarProps {
  sidebarCollapsed: boolean;
  onToggleSidebar: () => void;
  onOpenNavigation: () => void;
}

function ReadinessIndicator() {
  const { data, isPending, isError } = useReadinessQuery();
  const status = isError
    ? { label: "API unreachable", tone: "danger" as const }
    : isPending || !data
      ? { label: "Checking API", tone: "neutral" as const }
      : data.status === "ready"
        ? { label: "Platform Healthy", tone: "success" as const }
        : { label: "Dependencies degraded", tone: "warning" as const };

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className="inline-flex h-8 cursor-default items-center rounded-full focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
          aria-label={`Infrastructure status: ${status.label}`}
        >
          <StatusBadge label={status.label} tone={status.tone} />
        </span>
      </TooltipTrigger>
      <TooltipContent side="bottom">
        {data ? (
          <span className="block space-y-1.5">
            {data.checks.map((check) => (
              <span key={check.name} className="flex items-center justify-between gap-5">
                <span className="capitalize">{check.name}</span>
                <span className="text-white/70">
                  {check.status === "up" ? "Up" : "Down"} · {formatLatency(check.latency_ms)}
                </span>
              </span>
            ))}
            <span className="block border-t border-white/15 pt-1.5 text-[10px] leading-4 text-white/60">
              Infrastructure and dependency readiness only. Run outcomes are shown on Overview.
            </span>
          </span>
        ) : (
          <span>The Console has not received a readiness report yet.</span>
        )}
      </TooltipContent>
    </Tooltip>
  );
}

export function Topbar({ sidebarCollapsed, onToggleSidebar, onOpenNavigation }: TopbarProps) {
  const location = useLocation();
  const auth = useAuth();
  const queryClient = useQueryClient();
  const tenantContext = useTenantContext();
  const { data: liveness } = useLivenessQuery();
  const currentSection =
    pageTitles[location.pathname] ??
    (location.pathname.startsWith("/agents/")
      ? "Agent detail"
      : location.pathname.startsWith("/runs/")
        ? "Run detail"
        : "Console");
  const profile = auth.user?.profile;
  const displayName =
    (typeof profile?.name === "string" && profile.name) ||
    (typeof profile?.preferred_username === "string" && profile.preferred_username) ||
    "Signed in";
  const displayDetail =
    typeof profile?.email === "string" && profile.email ? profile.email : "OIDC session";

  const signOut = () => {
    clearTenantSelection();
    queryClient.clear();
    void auth.signoutRedirect();
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-line bg-white px-4 sm:px-6 lg:px-8">
      <Button
        variant="ghost"
        size="icon"
        className="lg:hidden"
        onClick={onOpenNavigation}
        aria-label="Open navigation"
      >
        <Menu aria-hidden="true" />
      </Button>

      <div className="hidden min-w-0 items-center gap-2 lg:flex" aria-label="Breadcrumb">
        <span className="text-[12px] font-medium text-ink-subtle">Console</span>
        <span className="text-ink-subtle" aria-hidden="true">
          /
        </span>
        <span className="truncate text-[13px] font-medium text-ink">{currentSection}</span>
      </div>

      <div className="flex min-w-0 items-center gap-2 lg:hidden">
        <span className="truncate text-[13px] font-semibold tracking-[-0.01em] text-ink">
          Enterprise Agent OS
        </span>
      </div>

      <div className="ml-auto flex shrink-0 items-center gap-2">
        {liveness ? (
          <span className="hidden items-center gap-1.5 rounded-full border border-line bg-[#fafafa] px-2.5 py-1 text-[11px] font-medium capitalize text-ink-muted sm:inline-flex">
            <Cloud className="size-3 text-ink-subtle" strokeWidth={1.9} aria-hidden="true" />
            {liveness.environment}
          </span>
        ) : null}

        <ReadinessIndicator />

        {tenantContext ? (
          <>
            <Separator orientation="vertical" className="hidden h-5 sm:block" />
            <label className="hidden items-center gap-1.5 rounded-full border border-line bg-white px-2.5 sm:flex">
              <Building2 className="size-3.5 shrink-0 text-ink-subtle" aria-hidden="true" />
              <span className="sr-only">Current tenant</span>
              <select
                aria-label="Current tenant"
                className="h-8 max-w-[190px] appearance-none bg-transparent pr-1 text-[11px] font-medium text-ink outline-none"
                value={tenantContext.tenant.tenant_id}
                onChange={(event) => tenantContext.selectTenant(event.target.value)}
              >
                {tenantContext.tenants.map((tenant) => (
                  <option key={tenant.tenant_id} value={tenant.tenant_id}>
                    {tenant.tenant_name}
                  </option>
                ))}
              </select>
            </label>
          </>
        ) : null}

        <Separator orientation="vertical" className="hidden h-5 sm:block" />

        <UserMenu name={displayName} detail={displayDetail} onSignOut={signOut} />

        <Separator orientation="vertical" className="hidden h-5 sm:block" />

        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="hidden lg:inline-flex"
              onClick={onToggleSidebar}
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {sidebarCollapsed ? (
                <PanelLeftOpen aria-hidden="true" />
              ) : (
                <PanelLeftClose aria-hidden="true" />
              )}
            </Button>
          </TooltipTrigger>
          <TooltipContent side="bottom">
            {sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          </TooltipContent>
        </Tooltip>

        <span className="hidden items-center gap-1.5 text-[11px] font-medium text-ink-subtle sm:inline-flex">
          <LockKeyhole className="size-3" strokeWidth={1.9} aria-hidden="true" />
          <span className={cn("hidden xl:inline")}>Private deployment</span>
        </span>
      </div>
    </header>
  );
}
