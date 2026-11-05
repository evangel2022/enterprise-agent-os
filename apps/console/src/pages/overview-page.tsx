import {
  Activity,
  ArrowRight,
  Bot,
  CheckCircle2,
  Clock3,
  RefreshCw,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  Badge,
  Button,
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatCard,
  StatusBadge,
  cn,
} from "@eaos/ui";

import { AgentStatusBadge, RiskBadge, SeedDataBadge } from "../components/agents/agent-badges";
import { ReadinessPanel } from "../components/readiness-panel";
import { SeedInventoryNotice } from "../components/seed-inventory-notice";
import { countDeclaredTools, statusCounts, statusOrder } from "../features/agents/agent-filters";
import { agentStatusPresentation, chartColors } from "../features/agents/presentation";
import { useDocumentTitle } from "../hooks/use-document-title";
import { presentError } from "../lib/errors";
import { useAgentsQuery, useReadinessQuery } from "../lib/queries";
import { useUiStore } from "../stores/ui-store";

export function OverviewPage() {
  useDocumentTitle("Overview");
  const reduceMotion = useUiStore((state) => state.reduceMotion);
  const agentsQuery = useAgentsQuery();
  const readinessQuery = useReadinessQuery();
  const data = agentsQuery.data;
  const agents = data?.items ?? [];
  const counts = statusCounts(agents);
  const highRiskCount = agents.filter((agent) => agent.risk_level === "high").length;
  const isLoading = agentsQuery.isPending;
  const queryError = agentsQuery.isError ? presentError(agentsQuery.error) : undefined;
  const recentAgents = [...agents]
    .sort((left, right) => Date.parse(right.registered_at) - Date.parse(left.registered_at))
    .slice(0, 4);

  const chartData = statusOrder.map((status) => ({
    status,
    label: agentStatusPresentation[status].label,
    count: counts[status],
  }));

  const refreshAll = () => {
    void agentsQuery.refetch();
    void readinessQuery.refetch();
  };

  const isRefreshing = agentsQuery.isFetching || readinessQuery.isFetching;

  return (
    <div>
      <PageHeader
        eyebrow="Workspace"
        title="Overview"
        description="A clear view of the governed agent workspace, its declared capabilities, and the services this foundation depends on."
        meta={
          <>
            <StatusBadge label="Phase 1-A foundation" tone="info" />
            <SeedDataBadge />
            <span className="text-[11px] text-ink-subtle">No production authentication</span>
          </>
        }
        actions={
          <>
            <Button variant="secondary" onClick={refreshAll} disabled={isRefreshing}>
              <RefreshCw className={cn(isRefreshing && "animate-spin")} aria-hidden="true" />
              Refresh
            </Button>
            <Button asChild>
              <Link to="/agents">
                View agents
                <ArrowRight aria-hidden="true" />
              </Link>
            </Button>
          </>
        }
      />

      <div className="mt-6 space-y-5">
        {data ? <SeedInventoryNotice notice={data.notice} /> : null}

        {queryError ? (
          <Card>
            <ErrorState
              title="The workspace couldn’t be loaded"
              description={queryError.description}
              requestId={queryError.requestId}
              onRetry={() => void agentsQuery.refetch()}
            />
          </Card>
        ) : isLoading ? (
          <Card>
            <LoadingState label="Loading the governed workspace…" />
          </Card>
        ) : data && agents.length === 0 ? (
          <Card>
            <EmptyState
              icon={Bot}
              title="No seed records are available"
              description="The API is reachable but returned an empty Phase 1-A inventory."
            />
          </Card>
        ) : data ? (
          <>
            <section
              aria-label="Workspace statistics"
              className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4"
            >
              <StatCard
                label="Registered records"
                value={data.registry_total}
                detail="Read-only seed inventory"
                icon={Bot}
              />
              <StatCard
                label="Active references"
                value={counts.active}
                detail="Reference state only; no runtime is running"
                icon={Activity}
              />
              <StatCard
                label="Declared tools"
                value={countDeclaredTools(agents)}
                detail="Tool contracts only; no MCP gateway"
                icon={Wrench}
              />
              <StatCard
                label="High-risk records"
                value={highRiskCount}
                detail="Require explicit governance before execution"
                icon={ShieldAlert}
              />
            </section>

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(320px,1fr)]">
              <Card className="flex min-w-0 flex-col">
                <CardHeader>
                  <div>
                    <CardTitle>Agent reference mix</CardTitle>
                    <p className="mt-1 text-[12px] text-ink-muted">
                      Distribution of the seeded agent inventory by reference state
                    </p>
                  </div>
                  <Badge variant="outline">Seed</Badge>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col pb-4">
                  <div
                    role="img"
                    aria-label={`Agent reference mix: ${chartData
                      .map((entry) => `${entry.label} ${entry.count}`)
                      .join(", ")}`}
                    className="h-[218px] w-full"
                  >
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={chartData}
                        layout="vertical"
                        margin={{ top: 8, right: 32, bottom: 4, left: 0 }}
                        accessibilityLayer
                      >
                        <XAxis type="number" hide allowDecimals={false} />
                        <YAxis
                          type="category"
                          dataKey="label"
                          axisLine={false}
                          tickLine={false}
                          width={74}
                          tick={{ fill: "#6e6e73", fontSize: 11 }}
                        />
                        <RechartsTooltip
                          cursor={{ fill: "#f7f7f9" }}
                          contentStyle={{
                            border: "1px solid #e5e5ea",
                            borderRadius: 10,
                            boxShadow: "0 10px 30px rgba(0,0,0,0.08)",
                            fontSize: 12,
                            padding: "8px 10px",
                          }}
                          labelStyle={{ color: "#6e6e73", fontSize: 11, marginBottom: 2 }}
                          itemStyle={{ color: "#1d1d1f" }}
                        />
                        <Bar
                          dataKey="count"
                          name="Agents"
                          barSize={12}
                          radius={[4, 4, 4, 4]}
                          isAnimationActive={!reduceMotion}
                          animationDuration={600}
                        >
                          {chartData.map((entry) => (
                            <Cell key={entry.status} fill={chartColors[entry.status]} />
                          ))}
                          <LabelList
                            dataKey="count"
                            position="right"
                            fill="#8e8e93"
                            fontSize={11}
                          />
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 border-t border-line pt-4 sm:grid-cols-4">
                    {chartData.map((entry) => (
                      <div key={entry.status} className="flex items-center gap-2">
                        <span
                          className="size-1.5 rounded-full"
                          style={{ backgroundColor: chartColors[entry.status] }}
                          aria-hidden="true"
                        />
                        <span className="text-[11px] text-ink-muted">{entry.label}</span>
                        <span className="ml-auto text-[11px] font-medium tabular-nums text-ink">
                          {entry.count}
                        </span>
                      </div>
                    ))}
                  </div>
                </CardContent>
                <CardFooter className="justify-between">
                  <span className="text-[11px] text-ink-subtle">
                    Illustrative seed records, not deployed agents
                  </span>
                  <Link
                    to="/agents"
                    className="inline-flex items-center gap-1 text-[12px] font-medium text-accent hover:underline"
                  >
                    Browse registry
                    <ArrowRight className="size-3" aria-hidden="true" />
                  </Link>
                </CardFooter>
              </Card>

              <ReadinessPanel />
            </div>

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(320px,1fr)]">
              <Card className="min-w-0">
                <CardHeader className="items-center">
                  <div>
                    <CardTitle>Recent seed records</CardTitle>
                    <p className="mt-1 text-[12px] text-ink-muted">
                      Latest additions to the reference inventory
                    </p>
                  </div>
                  <Link
                    to="/agents"
                    className="text-[12px] font-medium text-accent hover:underline"
                  >
                    View all
                  </Link>
                </CardHeader>
                <CardContent className="p-2 pt-3">
                  <ul className="divide-y divide-line">
                    {recentAgents.map((agent) => (
                      <li key={agent.id}>
                        <Link
                          to={`/agents/${agent.id}`}
                          className="group flex items-center gap-3 rounded-[10px] px-3 py-3 transition-colors hover:bg-[#fafafa] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
                        >
                          <span className="flex size-8 shrink-0 items-center justify-center rounded-[9px] border border-line bg-[#fafafa] text-ink-muted">
                            <Bot className="size-4" strokeWidth={1.7} aria-hidden="true" />
                          </span>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-[13px] font-medium text-ink group-hover:text-accent">
                              {agent.name}
                            </p>
                            <p className="mt-0.5 truncate text-[11px] text-ink-subtle">
                              {agent.owner} · {agent.declared_tools.length} declared tools
                            </p>
                          </div>
                          <AgentStatusBadge status={agent.status} />
                          <span className="hidden sm:inline-flex">
                            <RiskBadge risk={agent.risk_level} />
                          </span>
                          <ArrowRight
                            className="size-3.5 shrink-0 text-ink-subtle transition-transform group-hover:translate-x-0.5 group-hover:text-accent"
                            aria-hidden="true"
                          />
                        </Link>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>

              <Card className="min-w-0">
                <CardHeader>
                  <div>
                    <CardTitle>Release boundaries</CardTitle>
                    <p className="mt-1 text-[12px] text-ink-muted">
                      What this foundation does — and deliberately does not do
                    </p>
                  </div>
                </CardHeader>
                <CardContent className="space-y-5 pt-4">
                  <div>
                    <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-subtle">
                      Operating now
                    </p>
                    <ul className="space-y-2">
                      {[
                        "Read-only agent inventory with search and filters",
                        "Live PostgreSQL, Redis, and OPA readiness probes",
                        "Unified API contracts, errors, and dependency boundaries",
                      ].map((item) => (
                        <li
                          key={item}
                          className="flex items-start gap-2 text-[12px] leading-5 text-ink-muted"
                        >
                          <CheckCircle2
                            className="mt-0.5 size-3.5 shrink-0 text-success"
                            strokeWidth={2}
                            aria-hidden="true"
                          />
                          {item}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-[10px] border border-line bg-[#fafafa] p-3">
                    <p className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-subtle">
                      <Clock3 className="size-3" aria-hidden="true" />
                      Deferred to Phase 1-B+
                    </p>
                    <p className="text-[12px] leading-5 text-ink-muted">
                      Authentication, agent runtime, MCP gateway, policy management, approvals, and
                      audit evidence.
                    </p>
                    <Link
                      to="/settings"
                      className="mt-3 inline-flex items-center gap-1 text-[11px] font-medium text-accent hover:underline"
                    >
                      Review environment
                      <ArrowRight className="size-3" aria-hidden="true" />
                    </Link>
                  </div>
                </CardContent>
              </Card>
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}
