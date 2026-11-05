import { Cloud, LockKeyhole, Menu, PanelLeftClose, PanelLeftOpen, ShieldAlert } from "lucide-react";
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

import { useLivenessQuery, useReadinessQuery } from "../../lib/queries";
import { formatLatency } from "../../lib/format";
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
        ? { label: "All systems ready", tone: "success" as const }
        : { label: "Dependencies degraded", tone: "warning" as const };

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className="inline-flex h-8 cursor-default items-center rounded-full focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
          aria-label={`API status: ${status.label}`}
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
  const { data: liveness } = useLivenessQuery();
  const currentSection =
    pageTitles[location.pathname] ??
    (location.pathname.startsWith("/agents/") ? "Agent detail" : "Console");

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

        <Tooltip>
          <TooltipTrigger asChild>
            <span
              tabIndex={0}
              className="hidden h-8 cursor-default items-center gap-1.5 rounded-full border border-line bg-white px-2.5 text-[11px] font-medium text-ink-muted outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20 md:inline-flex"
              aria-label="Authentication is not configured in Phase 1-A"
            >
              <ShieldAlert className="size-3 text-warning" strokeWidth={1.9} aria-hidden="true" />
              No auth
            </span>
          </TooltipTrigger>
          <TooltipContent side="bottom" className="max-w-[280px]">
            Phase 1-A does not include identity or session authentication. The Console exposes
            read-only reference data and must not be treated as a production control plane.
          </TooltipContent>
        </Tooltip>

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
