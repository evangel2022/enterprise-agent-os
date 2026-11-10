import { Activity, AlertTriangle, ChevronLeft, ChevronRight, Terminal } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import type { ExecutionRun, ExecutionStatus } from "@eaos/api-client";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataTable,
  EmptyState,
  ErrorState,
  PageHeader,
  type DataTableColumn,
} from "@eaos/ui";

import { RunStatusLabel } from "../components/runs/run-outcome";
import { useDocumentTitle } from "../hooks/use-document-title";
import { presentError } from "../lib/errors";
import { useAgentsQuery, useRunsQuery } from "../lib/queries";
import {
  formatRunDateTime,
  formatRunDuration,
  shortRunId,
} from "../features/runs/presentation";
import { useTenantContext } from "../tenants/tenant-context";

const STATUS_OPTIONS: ReadonlyArray<{ value: ExecutionStatus | ""; label: string }> = [
  { value: "", label: "All statuses" },
  { value: "queued", label: "Queued" },
  { value: "running", label: "Running" },
  { value: "succeeded", label: "Succeeded" },
  { value: "failed", label: "Failed" },
];

const selectClassName =
  "h-9 w-full appearance-none rounded-[10px] border border-line-strong bg-white px-3 text-sm text-ink transition-[border-color,box-shadow] focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15";

function statusValue(value: string): ExecutionStatus | "" {
  return value === "queued" ||
    value === "running" ||
    value === "succeeded" ||
    value === "failed"
    ? value
    : "";
}

export function RunsTracesPage() {
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return <RunsWorkbench key={tenantId ?? "no-tenant"} />;
}

function RunsWorkbench() {
  useDocumentTitle("Runs & Traces");
  const agentsQuery = useAgentsQuery();
  const [agentId, setAgentId] = useState("");
  const [status, setStatus] = useState<ExecutionStatus | "">("");
  const [cursor, setCursor] = useState<string | null>(null);
  const [cursorHistory, setCursorHistory] = useState<Array<string | null>>([]);

  const runsQuery = useRunsQuery({
    agentId: agentId || undefined,
    status: status || undefined,
    cursor,
  });
  const agents = useMemo(
    () => agentsQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [agentsQuery.data],
  );
  const agentNames = useMemo(
    () => new Map(agents.map((agent) => [agent.id, agent.name])),
    [agents],
  );
  const error = runsQuery.isError ? presentError(runsQuery.error) : undefined;
  const hasMore = runsQuery.data?.has_more === true;
  const nextCursor = runsQuery.data?.next_cursor ?? null;
  const canGoBack = cursorHistory.length > 0;

  const resetCursor = (nextAgentId: string, nextStatus: ExecutionStatus | "") => {
    setAgentId(nextAgentId);
    setStatus(nextStatus);
    setCursor(null);
    setCursorHistory([]);
  };

  const goNext = () => {
    if (!nextCursor || !hasMore) {
      return;
    }
    setCursorHistory((history) => [...history, cursor]);
    setCursor(nextCursor);
  };

  const goBack = () => {
    if (cursorHistory.length === 0) {
      return;
    }
    setCursor(cursorHistory[cursorHistory.length - 1] ?? null);
    setCursorHistory(cursorHistory.slice(0, -1));
  };

  const columns: DataTableColumn<ExecutionRun>[] = [
    {
      id: "run",
      header: "Run",
      cell: (run) => (
        <div className="min-w-[150px]">
          <Link
            to={`/runs/${run.id}`}
            className="font-mono text-[12px] font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
            title={run.id}
          >
            {shortRunId(run.id)}
          </Link>
          <p className="mt-0.5 truncate font-mono text-[10px] text-ink-subtle">{run.id}</p>
        </div>
      ),
    },
    {
      id: "agent",
      header: "Agent",
      cell: (run) => (
        <span className="block max-w-[240px] truncate text-[12px] text-ink-muted">
          {agentNames.get(run.agent_id) ?? run.agent_id}
        </span>
      ),
    },
    {
      id: "status",
      header: "Status",
      cell: (run) => <RunStatusLabel run={run} />,
    },
    {
      id: "created",
      header: "Created / Started",
      headerClassName: "hidden lg:table-cell",
      className: "hidden lg:table-cell",
      cell: (run) => (
        <div className="text-[11px] leading-5 text-ink-muted">
          <p>{formatRunDateTime(run.created_at)}</p>
          {run.started_at ? (
            <p className="text-ink-subtle">started {formatRunDateTime(run.started_at)}</p>
          ) : null}
        </div>
      ),
    },
    {
      id: "duration",
      header: "Duration",
      headerClassName: "hidden md:table-cell",
      className: "hidden md:table-cell whitespace-nowrap text-[11px] text-ink-muted",
      cell: (run) => formatRunDuration(run),
    },
    {
      id: "error",
      header: "Error",
      cell: (run) =>
        run.error ? (
          <span
            className="inline-flex max-w-[220px] items-start gap-1.5 break-words text-[11px] leading-5 text-warning"
            title={run.error.message}
          >
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            {run.error.code}
          </span>
        ) : (
          <span className="text-[11px] text-ink-subtle">—</span>
        ),
    },
    {
      id: "open",
      header: <span className="sr-only">Open</span>,
      headerClassName: "w-12",
      className: "w-12 text-right",
      cell: (run) => (
        <Button asChild variant="ghost" size="icon">
          <Link to={`/runs/${run.id}`} aria-label={`Open run ${shortRunId(run.id)}`}>
            <ChevronRight aria-hidden="true" />
          </Link>
        </Button>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Operations"
        title="Runs & Traces"
        description="Inspect execution runs across the selected tenant. Filter by Agent or state, then open a Run for its full result."
        meta={
          <>
            <Badge variant="accent">Tenant-scoped</Badge>
            <span className="text-[11px] text-ink-subtle">Live API · Execution history</span>
          </>
        }
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => void runsQuery.refetch()}
              disabled={runsQuery.isFetching}
            >
              <Activity className={runsQuery.isFetching ? "animate-pulse" : undefined} />
              Refresh
            </Button>
          </>
        }
      />

      <div className="mt-6 space-y-5">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Run filters</CardTitle>
              <p className="mt-1 text-[12px] text-ink-muted">
                Filtering resets pagination so cursors are never reused across result sets.
              </p>
            </div>
            {agentId || status ? (
              <Badge variant="accent">
                {[agentId ? "Agent" : null, status ? "Status" : null]
                  .filter(Boolean)
                  .join(" · ")}
              </Badge>
            ) : null}
          </CardHeader>
          <CardContent className="grid gap-3 pt-4 md:grid-cols-2">
            <label className="space-y-1.5 text-[11px] font-medium text-ink-muted">
              <span>Agent</span>
              <select
                aria-label="Filter runs by Agent"
                className={selectClassName}
                value={agentId}
                onChange={(event) => resetCursor(event.target.value, status)}
              >
                <option value="">All Agents</option>
                {agents.map((agent) => (
                  <option key={agent.id} value={agent.id}>
                    {agent.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1.5 text-[11px] font-medium text-ink-muted">
              <span>Status</span>
              <select
                aria-label="Filter runs by status"
                className={selectClassName}
                value={status}
                onChange={(event) => resetCursor(agentId, statusValue(event.target.value))}
              >
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value || "all"} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          </CardContent>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader className="items-center pb-3">
            <div>
              <CardTitle>Execution runs</CardTitle>
              <p className="mt-1 text-[12px] text-ink-muted">
                {runsQuery.data
                  ? `${String(runsQuery.data.items.length)} run${runsQuery.data.items.length === 1 ? "" : "s"} on this page`
                  : "Loading persisted runs"}
              </p>
            </div>
            {hasMore ? <Badge variant="outline">More available</Badge> : null}
          </CardHeader>
          {error ? (
            <ErrorState
              title="Runs could not be loaded"
              description={error.description}
              requestId={error.requestId}
              onRetry={() => void runsQuery.refetch()}
            />
          ) : (
            <DataTable
              columns={columns}
              rows={runsQuery.data?.items ?? []}
              getRowKey={(run) => run.id}
              ariaLabel="Tenant execution runs"
              caption="Execution runs with Agent, status, timestamps, duration, and error code"
              isLoading={runsQuery.isPending}
              emptyState={
                <EmptyState
                  icon={Terminal}
                  title="No Runs match these filters"
                  description="Clear the Agent or status filter, or create a new execution from an active Agent."
                  compact
                  action={
                    agentId || status ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => resetCursor("", "")}
                      >
                        Clear filters
                      </Button>
                    ) : undefined
                  }
                />
              }
            />
          )}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3 text-[11px] text-ink-subtle">
            <span>{canGoBack ? "Cursor page" : "First page"}</span>
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={goBack} disabled={!canGoBack}>
                <ChevronLeft aria-hidden="true" />
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={goNext}
                disabled={!hasMore || !nextCursor}
              >
                Next
                <ChevronRight aria-hidden="true" />
              </Button>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
