import { zodResolver } from "@hookform/resolvers/zod";
import {
  Bot,
  ChevronDown,
  ChevronRight,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  SearchX,
} from "lucide-react";
import { useEffect, useMemo } from "react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";

import type { Agent } from "@eaos/api-client";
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
  Input,
  Label,
  PageHeader,
  Tooltip,
  TooltipContent,
  TooltipTrigger,
  cn,
  type DataTableColumn,
} from "@eaos/ui";

import { AgentStatusBadge, RiskBadge, SeedDataBadge } from "../components/agents/agent-badges";
import { SeedInventoryNotice } from "../components/seed-inventory-notice";
import {
  agentFilterSchema,
  emptyAgentFilters,
  filterAgents,
  readAgentFilters,
  writeAgentFilters,
  type AgentFilterValues,
} from "../features/agents/agent-filters";
import { useDocumentTitle } from "../hooks/use-document-title";
import { formatDate } from "../lib/format";
import { presentError } from "../lib/errors";
import { useAgentsQuery } from "../lib/queries";

const selectClassName =
  "h-9 w-full appearance-none rounded-[10px] border border-line-strong bg-white px-3 pr-8 text-sm text-ink transition-[border-color,box-shadow] focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15";

export function AgentsPage() {
  useDocumentTitle("Agents");
  const [searchParams, setSearchParams] = useSearchParams();
  const query = useAgentsQuery();
  const currentFilters = useMemo(() => readAgentFilters(searchParams), [searchParams]);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<AgentFilterValues>({
    resolver: zodResolver(agentFilterSchema),
    defaultValues: currentFilters,
    mode: "onSubmit",
  });

  useEffect(() => {
    reset(readAgentFilters(searchParams));
  }, [searchParams, reset]);

  const allAgents = query.data?.items ?? [];
  const visibleAgents = filterAgents(allAgents, currentFilters);
  const activeFilterCount = [
    currentFilters.search.length > 0,
    currentFilters.status !== "all",
    currentFilters.risk !== "all",
  ].filter(Boolean).length;
  const error = query.isError ? presentError(query.error) : undefined;

  const onApplyFilters = (values: AgentFilterValues) => {
    setSearchParams(writeAgentFilters(values));
  };

  const resetFilters = () => {
    reset(emptyAgentFilters);
    setSearchParams({}, { replace: true });
  };

  const columns: DataTableColumn<Agent>[] = [
    {
      id: "agent",
      header: "Agent",
      cell: (agent) => (
        <div className="flex min-w-[220px] items-center gap-3">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-[9px] border border-line bg-[#fafafa] text-ink-muted">
            <Bot className="size-4" strokeWidth={1.7} aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <Link
              to={`/agents/${agent.id}`}
              className="block truncate text-[13px] font-medium text-ink transition-colors hover:text-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
            >
              {agent.name}
            </Link>
            <p className="mt-0.5 max-w-[320px] truncate text-[11px] text-ink-subtle">
              {agent.summary}
            </p>
          </div>
        </div>
      ),
    },
    {
      id: "owner",
      header: "Owner",
      headerClassName: "hidden lg:table-cell",
      className: "hidden lg:table-cell",
      cell: (agent) => <span className="text-[12px] text-ink-muted">{agent.owner}</span>,
    },
    {
      id: "status",
      header: "State",
      cell: (agent) => <AgentStatusBadge status={agent.status} />,
    },
    {
      id: "risk",
      header: "Risk",
      headerClassName: "hidden sm:table-cell",
      className: "hidden sm:table-cell",
      cell: (agent) => <RiskBadge risk={agent.risk_level} />,
    },
    {
      id: "tools",
      header: "Tools",
      headerClassName: "hidden md:table-cell",
      className: "hidden md:table-cell",
      cell: (agent) => (
        <span className="text-[12px] tabular-nums text-ink-muted">
          {agent.declared_tools.length}
        </span>
      ),
    },
    {
      id: "reviewed",
      header: "Last reviewed",
      headerClassName: "hidden xl:table-cell",
      className: "hidden xl:table-cell",
      cell: (agent) => (
        <span className="text-[12px] tabular-nums text-ink-muted">
          {formatDate(agent.last_reviewed_at)}
        </span>
      ),
    },
    {
      id: "open",
      header: <span className="sr-only">Open</span>,
      headerClassName: "w-12",
      className: "w-12 text-right",
      cell: (agent) => (
        <Link
          to={`/agents/${agent.id}`}
          aria-label={`View ${agent.name}`}
          className="inline-flex size-7 items-center justify-center rounded-full text-ink-subtle transition-colors hover:bg-black/[0.045] hover:text-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
        >
          <ChevronRight className="size-4" aria-hidden="true" />
        </Link>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Workspace"
        title="Agents"
        description="Explore the read-only Phase 1-A agent inventory. Search and filter declared records; registration and execution remain out of scope."
        meta={
          <>
            <SeedDataBadge />
            <Badge variant="accent">
              {query.data ? `${String(query.data.registry_total)} seed records` : "Loading records"}
            </Badge>
            <span className="text-[11px] text-ink-subtle">Read-only · No runtime</span>
          </>
        }
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => void query.refetch()}
              disabled={query.isFetching}
            >
              <RefreshCw className={cn(query.isFetching && "animate-spin")} aria-hidden="true" />
              Refresh
            </Button>
            <Tooltip>
              <TooltipTrigger asChild>
                <span tabIndex={0} className="inline-flex rounded-[10px]">
                  <Button disabled aria-label="Register agent — planned for Phase 1-B">
                    <Plus aria-hidden="true" />
                    New agent
                  </Button>
                </span>
              </TooltipTrigger>
              <TooltipContent>
                Agent registration and lifecycle persistence are planned for Phase 1-B.
              </TooltipContent>
            </Tooltip>
          </>
        }
      />

      <div className="mt-6 space-y-5">
        {query.data ? <SeedInventoryNotice notice={query.data.notice} /> : null}

        <Card className="min-w-0">
          <CardHeader className="items-center">
            <div>
              <CardTitle>Filter inventory</CardTitle>
              <p className="mt-1 text-[12px] text-ink-muted">
                Search names, owners, tags, and declared tool names
              </p>
            </div>
            <span
              className="text-[11px] text-ink-subtle"
              aria-live="polite"
              data-testid="result-count"
            >
              {query.isPending
                ? "Loading…"
                : `${String(visibleAgents.length)} of ${String(allAgents.length)} records`}
            </span>
          </CardHeader>
          <CardContent className="pt-4">
            <form
              onSubmit={(event) => {
                void handleSubmit(onApplyFilters)(event);
              }}
              aria-label="Filter agents"
              className="grid items-end gap-3 md:grid-cols-[minmax(0,2fr)_minmax(150px,1fr)_minmax(150px,1fr)_auto]"
            >
              <div className="space-y-1.5">
                <Label htmlFor="agent-search">Search</Label>
                <div className="relative">
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-ink-subtle"
                    strokeWidth={1.9}
                    aria-hidden="true"
                  />
                  <Input
                    id="agent-search"
                    type="search"
                    placeholder="Search agents or tools"
                    className="pl-8"
                    aria-invalid={errors.search ? true : undefined}
                    aria-describedby={errors.search ? "agent-search-error" : undefined}
                    {...register("search")}
                  />
                </div>
                {errors.search ? (
                  <p id="agent-search-error" role="alert" className="text-[11px] text-danger">
                    {errors.search.message}
                  </p>
                ) : null}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="agent-status">Reference state</Label>
                <div className="relative">
                  <select id="agent-status" className={selectClassName} {...register("status")}>
                    <option value="all">All states</option>
                    <option value="active">Active</option>
                    <option value="pilot">Pilot</option>
                    <option value="review">In review</option>
                    <option value="draft">Draft</option>
                  </select>
                  <ChevronDown
                    className="pointer-events-none absolute right-2.5 top-1/2 size-3.5 -translate-y-1/2 text-ink-subtle"
                    aria-hidden="true"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="agent-risk">Risk</Label>
                <div className="relative">
                  <select id="agent-risk" className={selectClassName} {...register("risk")}>
                    <option value="all">All risk levels</option>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                  </select>
                  <ChevronDown
                    className="pointer-events-none absolute right-2.5 top-1/2 size-3.5 -translate-y-1/2 text-ink-subtle"
                    aria-hidden="true"
                  />
                </div>
              </div>

              <div className="flex items-center gap-2">
                <Button type="submit" className="h-9">
                  Apply
                </Button>
                {activeFilterCount > 0 ? (
                  <Button type="button" variant="ghost" onClick={resetFilters}>
                    <RotateCcw aria-hidden="true" />
                    Clear
                  </Button>
                ) : null}
              </div>
            </form>
          </CardContent>
        </Card>

        <Card className="min-w-0 overflow-hidden">
          <CardHeader className="items-center pb-3">
            <div>
              <CardTitle>Agent inventory</CardTitle>
              <p className="mt-1 text-[12px] text-ink-muted">
                Reference records from the version-controlled seed manifest
              </p>
            </div>
            {activeFilterCount > 0 ? (
              <Badge variant="accent">
                {activeFilterCount} {activeFilterCount === 1 ? "filter" : "filters"}
              </Badge>
            ) : null}
          </CardHeader>

          {error ? (
            <ErrorState
              title="The agent inventory couldn’t be loaded"
              description={error.description}
              requestId={error.requestId}
              onRetry={() => void query.refetch()}
            />
          ) : (
            <DataTable
              columns={columns}
              rows={visibleAgents}
              getRowKey={(agent) => agent.id}
              ariaLabel="Read-only agent inventory"
              caption="Agent records, reference state, risk, declared tools, and review dates"
              isLoading={query.isPending}
              emptyState={
                allAgents.length === 0 ? (
                  <EmptyState
                    icon={Bot}
                    title="No agent records are available"
                    description="The API is reachable but the Phase 1-A seed inventory is empty."
                    compact
                  />
                ) : (
                  <EmptyState
                    icon={SearchX}
                    title="No agents match these filters"
                    description="Try a broader search or clear the reference state and risk filters."
                    compact
                    action={
                      <Button variant="secondary" size="sm" onClick={resetFilters}>
                        Clear filters
                      </Button>
                    }
                  />
                )
              }
            />
          )}
        </Card>

        <p className="px-1 text-[11px] leading-5 text-ink-subtle">
          Seed records are illustrative governance data, not live deployments. Selection, creation,
          lifecycle changes, and execution are not available in Phase 1-A.
        </p>
      </div>
    </div>
  );
}
