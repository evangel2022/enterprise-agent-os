import { Boxes, Circle, Database, RefreshCw, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import {
  Button,
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
  ErrorState,
  LoadingState,
  StatusBadge,
  Tooltip,
  TooltipContent,
  TooltipTrigger,
  cn,
} from "@eaos/ui";

import { formatLatency } from "../lib/format";
import { presentError } from "../lib/errors";
import { useReadinessQuery } from "../lib/queries";

const dependencyIcons: Record<string, LucideIcon> = {
  postgresql: Database,
  redis: Boxes,
  opa: ShieldCheck,
};

const dependencyLabels: Record<string, string> = {
  postgresql: "PostgreSQL",
  redis: "Redis",
  opa: "Open Policy Agent",
};

function checkedAtLabel(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Just now";
  }
  return new Intl.DateTimeFormat("en", {
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
  }).format(date);
}

export function ReadinessPanel({ className }: { className?: string }) {
  const query = useReadinessQuery();
  const error = query.isError ? presentError(query.error) : undefined;

  return (
    <Card className={cn("flex h-full flex-col", className)}>
      <CardHeader className="items-center">
        <div>
          <CardTitle>Platform readiness</CardTitle>
          <p className="mt-1 text-[12px] text-ink-muted">Live dependency probes</p>
        </div>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              className="size-8"
              onClick={() => void query.refetch()}
              disabled={query.isFetching}
              aria-label="Refresh dependency readiness"
            >
              <RefreshCw className={cn(query.isFetching && "animate-spin")} aria-hidden="true" />
            </Button>
          </TooltipTrigger>
          <TooltipContent>Run readiness probes again</TooltipContent>
        </Tooltip>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col">
        {query.isPending ? (
          <LoadingState label="Probing dependencies…" compact />
        ) : error ? (
          <ErrorState
            title="Readiness unavailable"
            description={error.description}
            requestId={error.requestId}
            onRetry={() => void query.refetch()}
            compact
          />
        ) : query.data ? (
          <>
            <div className="mb-4 flex items-center justify-between gap-3 rounded-[10px] bg-[#fafafa] px-3 py-2.5">
              <div className="flex items-center gap-2">
                <span
                  className={cn(
                    "size-2 rounded-full",
                    query.data.status === "ready" ? "bg-success" : "bg-warning",
                  )}
                  aria-hidden="true"
                />
                <span className="text-[12px] font-medium text-ink">
                  {query.data.status === "ready" ? "All dependencies up" : "Dependency degraded"}
                </span>
              </div>
              <StatusBadge
                label={query.data.status === "ready" ? "Ready" : "Degraded"}
                tone={query.data.status === "ready" ? "success" : "warning"}
              />
            </div>
            <ul className="space-y-1">
              {query.data.checks.map((check) => {
                const Icon = dependencyIcons[check.name] ?? Circle;
                return (
                  <li
                    key={check.name}
                    className="flex items-center gap-3 rounded-[9px] px-1.5 py-2.5"
                    title={check.detail}
                  >
                    <span className="flex size-7 items-center justify-center rounded-lg border border-line bg-white text-ink-subtle">
                      <Icon className="size-[14px]" strokeWidth={1.8} aria-hidden="true" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[12px] font-medium text-ink">
                        {dependencyLabels[check.name] ?? check.name}
                      </p>
                      <p className="truncate text-[10px] text-ink-subtle">{check.detail}</p>
                    </div>
                    <div className="text-right">
                      <span
                        className={cn(
                          "text-[11px] font-medium capitalize",
                          check.status === "up" ? "text-success" : "text-danger",
                        )}
                      >
                        {check.status === "up" ? "Up" : "Down"}
                      </span>
                      <p className="text-[10px] tabular-nums text-ink-subtle">
                        {formatLatency(check.latency_ms)}
                      </p>
                    </div>
                  </li>
                );
              })}
            </ul>
          </>
        ) : null}
      </CardContent>
      <CardFooter className="justify-between text-[10px] text-ink-subtle">
        <span>Checked {query.data ? checkedAtLabel(query.data.checked_at) : "—"}</span>
        <span>Auto-refresh 30s</span>
      </CardFooter>
    </Card>
  );
}
