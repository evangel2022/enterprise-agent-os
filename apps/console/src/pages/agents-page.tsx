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
  cn,
  type DataTableColumn,
} from "@eaos/ui";

import { AgentStatusBadge, RiskBadge } from "../components/agents/agent-badges";
import {
  agentFilterSchema,
  agentTypeOptions,
  emptyAgentFilters,
  filterAgentsBySearch,
  readAgentFilters,
  writeAgentFilters,
  type AgentFilterValues,
} from "../features/agents/agent-filters";
import { agentTypeLabel } from "../features/agents/presentation";
import { usePermissions } from "../auth/permissions";
import { useDocumentTitle } from "../hooks/use-document-title";
import { formatDate } from "../lib/format";
import { presentError } from "../lib/errors";
import { useAgentsQuery } from "../lib/queries";

const selectClassName =
  "h-9 w-full appearance-none rounded-[10px] border border-line-strong bg-white px-3 pr-8 text-sm text-ink transition-[border-color,box-shadow] focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15";

export function AgentsPage() {
  useDocumentTitle("Agents");
  const [searchParams, setSearchParams] = useSearchParams();
  const permissions = usePermissions();
  const canCreate = permissions.has("agent:create");
  const currentFilters = useMemo(() => readAgentFilters(searchParams), [searchParams]);
  const serverFilters = useMemo(
    () => ({
      status: currentFilters.status === "all" ? undefined : currentFilters.status,
      risk: currentFilters.risk === "all" ? undefined : currentFilters.risk,
      agentType: currentFilters.agentType === "all" ? undefined : currentFilters.agentType,
    }),
    [currentFilters.status, currentFilters.risk, currentFilters.agentType],
  );
  const query = useAgentsQuery(serverFilters);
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

  const pages = query.data?.pages ?? [];
  const allAgents = pages.flatMap((page) => page.items);
  const lastPage = pages.at(-1);
  const hasMore = lastPage?.has_more ?? false;
  const nextCursor = lastPage?.next_cursor ?? null;
  const canLoadMore = Boolean(hasMore && nextCursor);
  const visibleAgents = filterAgentsBySearch(allAgents, currentFilters.search);
  const activeFilterCount = [
    currentFilters.search.length > 0,
    currentFilters.status !== "all",
    currentFilters.risk !== "all",
    currentFilters.agentType !== "all",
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
        <div className="flex min-w-[240px] items-center gap-3">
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
            <p className="mt-0.5 max-w-[360px] truncate text-[11px] text-ink-subtle">
              {agent.description || "No description"}
            </p>
          </div>
        </div>
      ),
    },
    {
      id: "type",
      header: "Type",
      headerClassName: "hidden lg:table-cell",
      className: "hidden lg:table-cell",
      cell: (agent) => (
        <span className="text-[12px] text-ink-muted">{agentTypeLabel[agent.agent_type]}</span>
      ),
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
      id: "revision",
      header: "Rev.",
      headerClassName: "hidden md:table-cell",
      className: "hidden md:table-cell",
      cell: (agent) => (
        <span className="text-[12px] tabular-nums text-ink-muted">{agent.revision}</span>
      ),
    },
    {
      id: "updated",
      header: "Updated",
      headerClassName: "hidden xl:table-cell",
      className: "hidden xl:table-cell",
      cell: (agent) => (
        <span className="text-[12px] tabular-nums text-ink-muted">
          {formatDate(agent.updated_at)}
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
        description="Explore the tenant-scoped Agent registry. Create Agents, manage lifecycle state, and execute active Agents when your role permits."
        meta={
          <>
            <Badge variant="accent">
              {query.data ? `${allAgents.length} loaded${hasMore ? "+" : ""}` : "Loading records"}
            </Badge>
            <span className="text-[11px] text-ink-subtle">Lifecycle-enabled · Live API</span>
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
            {canCreate ? (
              <Button asChild>
                <Link to="/agents/new">
                  <Plus aria-hidden="true" />
                  New agent
                </Link>
              </Button>
            ) : null}
          </>
        }
      />

      <div className="mt-6 space-y-5">
        <Card className="min-w-0">
          <CardHeader className="items-center">
            <div>
              <CardTitle>Filter inventory</CardTitle>
              <p className="mt-1 text-[12px] text-ink-muted">
                Search names, slugs, descriptions, and Agent types
              </p>
            </div>
            <span
              className="text-[11px] text-ink-subtle"
              aria-live="polite"
              data-testid="result-count"
            >
              {query.isPending
                ? "Loading…"
                : `${String(visibleAgents.length)} of ${String(allAgents.length)} loaded records`}
            </span>
          </CardHeader>
          <CardContent className="pt-4">
            <form
              onSubmit={(event) => {
                void handleSubmit(onApplyFilters)(event);
              }}
              aria-label="Filter agents"
              className="grid items-end gap-3 md:grid-cols-[minmax(0,2fr)_minmax(130px,1fr)_minmax(130px,1fr)_minmax(140px,1fr)_auto]"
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
                    placeholder="Search agents"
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
                <Label htmlFor="agent-status">State</Label>
                <div className="relative">
                  <select id="agent-status" className={selectClassName} {...register("status")}>
                    <option value="all">All states</option>
                    <option value="draft">Draft</option>
                    <option value="active">Active</option>
                    <option value="disabled">Disabled</option>
                    <option value="archived">Archived</option>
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

              <div className="space-y-1.5">
                <Label htmlFor="agent-type">Agent type</Label>
                <div className="relative">
                  <select id="agent-type" className={selectClassName} {...register("agentType")}>
                    <option value="all">All types</option>
                    {agentTypeOptions
                      .filter((type) => type !== "all")
                      .map((type) => (
                        <option key={type} value={type}>
                          {agentTypeLabel[type]}
                        </option>
                      ))}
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
                Records returned by the selected tenant API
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
              ariaLabel="Agent registry"
              caption="Tenant-scoped Agent records, type, state, risk, revision, and update time"
              isLoading={query.isPending}
              emptyState={
                allAgents.length === 0 ? (
                  <EmptyState
                    icon={Bot}
                    title="No Agents in this tenant"
                    description="The API is reachable but this tenant has no Agent records."
                    compact
                  />
                ) : (
                  <EmptyState
                    icon={SearchX}
                    title="No agents match these filters"
                    description="Try a broader search or clear the state and risk filters."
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

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3 text-[11px] text-ink-subtle">
            {hasMore ? (
              canLoadMore ? (
                <>
                  <span>More records are available.</span>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void query.fetchNextPage()}
                    disabled={query.isFetchingNextPage}
                  >
                    {query.isFetchingNextPage ? "Loading…" : "Load more"}
                  </Button>
                </>
              ) : (
                <span role="alert">
                  The API reported more records but did not provide a next cursor.
                </span>
              )
            ) : (
              <span>{allAgents.length > 0 ? "End of list" : "No records to paginate"}</span>
            )}
          </div>
        </Card>

        <p className="px-1 text-[11px] leading-5 text-ink-subtle">
          Creation and lifecycle actions require the corresponding tenant permission. Execution is
          limited to active Agents. Approval workflow, advanced policy binding, and compliance audit
          remain deferred.
        </p>
      </div>
    </div>
  );
}
