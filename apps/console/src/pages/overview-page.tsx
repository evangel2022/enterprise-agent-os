import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  Clock3,
  Gauge,
  RefreshCw,
  ShieldAlert,
  Terminal,
  TimerReset,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { OperationsSummaryWindow } from "@eaos/api-client";
import { ApiError } from "@eaos/api-client";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
  cn,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  StatCard,
  StatusBadge,
} from "@eaos/ui";

import {
  formatRate,
  formatRecentRunTime,
  formatRefreshedAt,
  formatShortWindowLabel,
  formatTrendDate,
  formatTrendTick,
  formatWindowLabel,
  shortId,
} from "../features/operations/presentation";
import { runStatusView, shortRunId } from "../features/runs/presentation";
import { useDocumentTitle } from "../hooks/use-document-title";
import { presentError } from "../lib/errors";
import {
  useOperationsSummaryQuery,
  useRecentRunsQuery,
} from "../lib/queries";
import { useTenantContext } from "../tenants/tenant-context";

const WINDOW_OPTIONS: ReadonlyArray<{
  value: OperationsSummaryWindow;
  label: string;
  accessibleLabel: string;
}> = [
  { value: "7d", label: "7 Days", accessibleLabel: "Show last 7 days of Run metrics" },
  { value: "30d", label: "30 Days", accessibleLabel: "Show last 30 days of Run metrics" },
];

function operationsErrorTitle(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) {
      return "Session expired";
    }
    if (error.status === 403) {
      return "Operations access is unavailable";
    }
    if (error.status === 422) {
      return "The selected time window is invalid";
    }
    if (error.status >= 500) {
      return "Operations summary is unavailable";
    }
  }
  return "Operations summary couldn’t be loaded";
}

function TrendTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: ReadonlyArray<{ name?: string; value?: number; color?: string }>;
  label?: string | number;
}) {
  if (!active || !payload?.length) {
    return null;
  }
  return (
    <div className="rounded-[10px] border border-line bg-white p-3 shadow-card">
      <p className="text-[11px] font-semibold text-ink">
        {formatTrendDate(String(label ?? ""))}
      </p>
      <div className="mt-2 space-y-1.5">
        {payload.map((entry) => (
          <div
            key={entry.name}
            className="flex min-w-[150px] items-center justify-between gap-4 text-[11px]"
          >
            <span className="flex items-center gap-1.5 text-ink-muted">
              <span
                className="size-1.5 rounded-full"
                style={{ backgroundColor: entry.color }}
                aria-hidden="true"
              />
              {entry.name}
            </span>
            <span className="font-medium tabular-nums text-ink">{entry.value ?? 0}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function LoadingOverview() {
  return (
    <div className="space-y-5" aria-label="Loading Agent Operations">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }, (_, index) => (
          <Card key={index} className="min-h-[148px] p-5">
            <div className="flex items-start justify-between gap-4">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="size-7 rounded-lg" />
            </div>
            <Skeleton className="mt-6 h-8 w-20" />
            <Skeleton className="mt-2 h-3 w-36" />
          </Card>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(320px,1fr)]">
        <Card className="min-h-[360px] p-5">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="mt-2 h-3 w-52" />
          <Skeleton className="mt-6 h-[260px] w-full rounded-xl" />
        </Card>
        <Card className="min-h-[360px] p-5">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="mt-4 h-3 w-48" />
          <div className="mt-6 space-y-3">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-16 w-full rounded-[10px]" />
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

function SecondaryPulse({ summary }: { summary: NonNullable<ReturnType<typeof useOperationsSummaryQuery>["data"]> }) {
  const metrics = [
    { label: "Queued", value: summary.runs.queued, icon: Clock3 },
    { label: "Running", value: summary.runs.running, icon: TimerReset },
    {
      label: "Before dispatch",
      value: summary.runs.before_dispatch_interrupted,
      icon: AlertTriangle,
    },
    { label: "Draft Agents", value: summary.agents.draft, icon: Bot },
    { label: "Disabled Agents", value: summary.agents.disabled, icon: ShieldAlert },
    { label: "Archived Agents", value: summary.agents.archived, icon: CheckCircle2 },
  ];

  return (
    <Card>
      <CardContent className="grid grid-cols-2 divide-line sm:grid-cols-3 sm:divide-x xl:grid-cols-6">
        {metrics.map(({ label, value, icon: Icon }) => (
          <div key={label} className="flex items-center gap-3 px-3 py-4 first:pl-0 last:pr-0">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-[9px] bg-[#fafafa] text-ink-subtle">
              <Icon className="size-4" strokeWidth={1.7} aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="truncate text-[11px] text-ink-muted">{label}</p>
              <p className="mt-0.5 text-[18px] font-semibold leading-none tabular-nums text-ink">
                {value}
              </p>
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function TrendChart({
  summary,
  window,
}: {
  summary: NonNullable<ReturnType<typeof useOperationsSummaryQuery>["data"]>;
  window: OperationsSummaryWindow;
}) {
  const chartLabel = summary.trend
    .map(
      (bucket) =>
        `${bucket.date}: total ${bucket.total}, succeeded ${bucket.succeeded}, failed ${bucket.failed}, unknown ${bucket.unknown_outcome}`,
    )
    .join("; ");

  return (
    <Card className="flex min-w-0 flex-col">
      <CardHeader>
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Execution trend</CardTitle>
            <Badge variant="outline">Server-computed</Badge>
          </div>
          <p className="mt-1 text-[12px] text-ink-muted">
            Daily Runs · {window === "7d" ? "Rolling 7×24h" : "Rolling 30×24h"} · UTC calendar
            dates
          </p>
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-ink-subtle">
          <Clock3 className="size-3" aria-hidden="true" />
          {summary.trend.length} daily buckets
        </div>
      </CardHeader>
      <CardContent className="flex-1 pb-2">
        <div
          role="img"
          aria-label={`Execution trends by UTC day. ${chartLabel}`}
          className="h-[292px] w-full"
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={summary.trend}
              margin={{ top: 8, right: 8, left: -18, bottom: 0 }}
              accessibilityLayer
            >
              <CartesianGrid vertical={false} stroke="#ececef" strokeDasharray="3 3" />
              <XAxis
                dataKey="date"
                axisLine={false}
                tickLine={false}
                minTickGap={28}
                interval="preserveStartEnd"
                tickFormatter={formatTrendTick}
                tick={{ fill: "#8e8e93", fontSize: 11 }}
              />
              <YAxis
                allowDecimals={false}
                axisLine={false}
                tickLine={false}
                width={44}
                tick={{ fill: "#8e8e93", fontSize: 11 }}
              />
              <RechartsTooltip
                content={<TrendTooltip />}
                cursor={{ stroke: "#d8d8dd", strokeDasharray: "3 3" }}
              />
              <Legend
                verticalAlign="top"
                height={30}
                iconType="circle"
                iconSize={7}
                wrapperStyle={{ fontSize: 11, color: "#6e6e73", paddingBottom: 8 }}
              />
              <Line
                type="monotone"
                dataKey="total"
                name="Total"
                stroke="#1d1d1f"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 3 }}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="succeeded"
                name="Succeeded"
                stroke="#248a5b"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 3 }}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="failed"
                name="Failed"
                stroke="#c2413b"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 3 }}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="unknown_outcome"
                name="Unknown outcome"
                stroke="#b7791f"
                strokeWidth={2}
                strokeDasharray="5 4"
                dot={false}
                activeDot={{ r: 3 }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
      <CardFooter className="justify-between">
        <span className="text-[11px] text-ink-subtle">
          Empty calendar days remain visible at zero.
        </span>
        <span className="text-[11px] text-ink-subtle">Unknown is included in Failed.</span>
      </CardFooter>
    </Card>
  );
}

function AttentionRow({
  icon: Icon,
  label,
  count,
  description,
  tone = "neutral",
}: {
  icon: typeof AlertTriangle;
  label: string;
  count: number;
  description: string;
  tone?: "warning" | "danger" | "neutral" | "info";
}) {
  const toneClass = {
    warning: "border-[#ecd9b0] bg-[#fffdf8]",
    danger: "border-[#f0d2cb] bg-[#fffaf9]",
    neutral: "border-line bg-white",
    info: "border-[#d9e2f2] bg-[#fafcff]",
  }[tone];
  const iconClass = {
    warning: "bg-[#fbf1de] text-[#9a5b00]",
    danger: "bg-danger-soft text-danger",
    neutral: "bg-[#f5f5f7] text-ink-subtle",
    info: "bg-[#eef4fd] text-[#315f9e]",
  }[tone];

  return (
    <Link
      to="/runs"
      className={cn(
        "group flex items-center gap-3 rounded-[10px] border p-3.5 transition-colors hover:border-line-strong focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20",
        toneClass,
      )}
    >
      <span className={cn("flex size-8 shrink-0 items-center justify-center rounded-[9px]", iconClass)}>
        <Icon className="size-4" strokeWidth={1.8} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-3">
          <p className="text-[12px] font-semibold text-ink">{label}</p>
          <p className="text-[20px] font-semibold leading-none tabular-nums text-ink">{count}</p>
        </div>
        <p className="mt-1 text-[11px] leading-4 text-ink-muted">{description}</p>
      </div>
      <ArrowRight
        className="size-3.5 shrink-0 text-ink-subtle transition-transform group-hover:translate-x-0.5 group-hover:text-accent"
        aria-hidden="true"
      />
    </Link>
  );
}

function OperationalAttention({
  summary,
}: {
  summary: NonNullable<ReturnType<typeof useOperationsSummaryQuery>["data"]>;
}) {
  const totalAttention =
    summary.runs.unknown_outcome +
    summary.runs.before_dispatch_interrupted +
    summary.runs.failed +
    summary.runs.queued +
    summary.runs.running;

  return (
    <Card className="flex min-w-0 flex-col">
      <CardHeader>
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Operational attention</CardTitle>
            <Badge variant="outline">Counts only</Badge>
          </div>
          <p className="mt-1 text-[12px] text-ink-muted">
            Facts from the selected Run window and current Agent state.
          </p>
        </div>
      </CardHeader>
      <CardContent className="flex-1 space-y-2.5 pb-3">
        {totalAttention === 0 ? (
          <div className="rounded-[10px] border border-[#d9eadf] bg-[#fbfefc] p-4">
            <p className="flex items-center gap-2 text-[12px] font-semibold text-[#216b49]">
              <CheckCircle2 className="size-4" aria-hidden="true" />
              No operational exceptions in this window
            </p>
            <p className="mt-1.5 text-[11px] leading-5 text-ink-muted">
              No Unknown Outcome, before-dispatch interruption, failed, queued, or running Runs
              were recorded for the selected window.
            </p>
          </div>
        ) : null}

        <AttentionRow
          icon={AlertTriangle}
          label="Unknown Outcome"
          count={summary.runs.unknown_outcome}
          description="Result cannot be confirmed. Included in Failed; investigate before re-execution."
          tone="warning"
        />
        <AttentionRow
          icon={ShieldAlert}
          label="Before Dispatch Interrupted"
          count={summary.runs.before_dispatch_interrupted}
          description="Interrupted before provider dispatch. Included in Failed, not Unknown Outcome."
          tone="warning"
        />
        <AttentionRow
          icon={AlertTriangle}
          label="Failed Runs"
          count={summary.runs.failed}
          description="All terminal failures, including the two interruption subsets."
          tone="danger"
        />
        <div className="grid grid-cols-2 gap-2.5">
          <AttentionRow
            icon={Clock3}
            label="Queued"
            count={summary.runs.queued}
            description="Waiting to start."
            tone="neutral"
          />
          <AttentionRow
            icon={TimerReset}
            label="Running"
            count={summary.runs.running}
            description="Currently executing."
            tone="info"
          />
        </div>

        <p className="pt-1 text-[11px] leading-4 text-ink-subtle">
          The summary API returns aggregate counts, not individual exception records. Open Global
          Runs to inspect failed Run details. Exact Unknown Outcome filtering is not available on the
          Runs page.
        </p>
      </CardContent>
      <CardFooter>
        <Link
          to="/runs"
          className="inline-flex items-center gap-1 text-[12px] font-medium text-accent hover:underline"
        >
          Inspect Global Runs
          <ArrowRight className="size-3" aria-hidden="true" />
        </Link>
      </CardFooter>
    </Card>
  );
}

function RecentRuns() {
  const query = useRecentRunsQuery();
  const error = query.isError ? presentError(query.error) : undefined;
  const runs = query.data?.items.slice(0, 5) ?? [];

  return (
    <Card className="flex min-w-0 flex-col">
      <CardHeader>
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Recent Runs</CardTitle>
            <Badge variant="outline">Latest 5</Badge>
          </div>
          <p className="mt-1 text-[12px] text-ink-muted">
            Latest ExecutionRuns from the current tenant. Not a unified activity or audit log.
          </p>
        </div>
        <Link
          to="/runs"
          className="text-[12px] font-medium text-accent hover:underline"
        >
          View all
        </Link>
      </CardHeader>
      <CardContent className="p-2 pt-2">
        {query.isPending ? (
          <div className="space-y-2 p-2" role="status" aria-label="Loading recent Runs">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-14 w-full rounded-[9px]" />
            ))}
          </div>
        ) : error ? (
          <ErrorState
            compact
            title="Recent Runs couldn’t be loaded"
            description={error.description}
            requestId={error.requestId}
            onRetry={() => void query.refetch()}
          />
        ) : runs.length === 0 ? (
          <EmptyState
            compact
            icon={Terminal}
            title="No Runs yet"
            description="No ExecutionRuns exist for this tenant in the current API page."
          />
        ) : (
          <ul className="divide-y divide-line">
            {runs.map((run) => {
              const view = runStatusView(run);
              return (
                <li key={run.id}>
                  <Link
                    to={`/runs/${run.id}`}
                    className="group flex items-center gap-3 rounded-[9px] px-3 py-3 transition-colors hover:bg-[#fafafa] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
                  >
                    <span className="flex size-8 shrink-0 items-center justify-center rounded-[8px] border border-line bg-[#fafafa] text-ink-subtle">
                      <Terminal className="size-3.5" strokeWidth={1.7} aria-hidden="true" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="font-mono text-[12px] font-medium text-ink group-hover:text-accent">
                        {shortRunId(run.id)}
                      </p>
                      <p
                        className="mt-0.5 truncate text-[11px] text-ink-subtle"
                        title={`${run.agent_id} · ${run.created_at}`}
                      >
                        Agent {shortId(run.agent_id)} · {formatRecentRunTime(run.created_at)}
                      </p>
                    </div>
                    <StatusBadge label={view.label} tone={view.tone} />
                    <ArrowRight
                      className="hidden size-3.5 shrink-0 text-ink-subtle transition-transform group-hover:translate-x-0.5 group-hover:text-accent sm:block"
                      aria-hidden="true"
                    />
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
      <CardFooter className="justify-between">
        <span className="text-[11px] text-ink-subtle">
          Source: GET /api/v1/runs · first page
        </span>
        <Link
          to="/runs"
          className="inline-flex items-center gap-1 text-[12px] font-medium text-accent hover:underline"
        >
          Open Runs
          <ArrowRight className="size-3" aria-hidden="true" />
        </Link>
      </CardFooter>
    </Card>
  );
}

function QuickNavigation() {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div>
          <CardTitle>Quick navigation</CardTitle>
          <p className="mt-1 text-[12px] text-ink-muted">
            Continue into the existing operational workflows.
          </p>
        </div>
      </CardHeader>
      <CardContent className="space-y-2.5 pb-5">
        <Link
          to="/agents"
          className="group flex items-center gap-3 rounded-[10px] border border-line p-3.5 transition-colors hover:border-line-strong hover:bg-[#fafafa] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
        >
          <span className="flex size-9 items-center justify-center rounded-[9px] bg-[#fafafa] text-ink-muted">
            <Bot className="size-[17px]" strokeWidth={1.7} aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-[12px] font-semibold text-ink group-hover:text-accent">
              Agent Registry
            </p>
            <p className="mt-0.5 text-[11px] leading-4 text-ink-muted">
              Browse and govern the current tenant’s Agents.
            </p>
          </div>
          <ArrowRight className="size-3.5 text-ink-subtle" aria-hidden="true" />
        </Link>
        <Link
          to="/runs"
          className="group flex items-center gap-3 rounded-[10px] border border-line p-3.5 transition-colors hover:border-line-strong hover:bg-[#fafafa] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
        >
          <span className="flex size-9 items-center justify-center rounded-[9px] bg-[#fafafa] text-ink-muted">
            <Activity className="size-[17px]" strokeWidth={1.7} aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-[12px] font-semibold text-ink group-hover:text-accent">
              Global Runs
            </p>
            <p className="mt-0.5 text-[11px] leading-4 text-ink-muted">
              Inspect execution details, status and failure evidence.
            </p>
          </div>
          <ArrowRight className="size-3.5 text-ink-subtle" aria-hidden="true" />
        </Link>
        <p className="pt-1 text-[11px] leading-4 text-ink-subtle">
          Approvals and compliance Audit are not implemented and are intentionally not shown as
          operational modules.
        </p>
      </CardContent>
    </Card>
  );
}

export function OverviewPage() {
  useDocumentTitle("Agent Operations");
  const [window, setWindow] = useState<OperationsSummaryWindow>("7d");
  const tenant = useTenantContext()?.tenant;
  const summaryQuery = useOperationsSummaryQuery(window);
  const recentQuery = useRecentRunsQuery();

  const summary = summaryQuery.data;
  const summaryError = summaryQuery.isError ? presentError(summaryQuery.error) : undefined;
  const isRefreshing = summaryQuery.isFetching || recentQuery.isFetching;
  const isEmpty = summary !== undefined && summary.agents.total === 0 && summary.runs.total === 0;

  const refresh = () => {
    void summaryQuery.refetch();
    void recentQuery.refetch();
  };

  return (
    <div>
      <PageHeader
        eyebrow="Operations"
        title="Agent Operations"
        description="Monitor Agent health, execution activity and operational risks."
        meta={
          <>
            <Badge variant="outline">Tenant · {tenant?.tenant_name ?? "Current tenant"}</Badge>
            <span className="text-[11px] text-ink-subtle">
              Agent counts: current state · Run metrics: {formatWindowLabel(window)}
            </span>
            <span className="inline-flex items-center gap-1 text-[11px] text-ink-subtle">
              <Clock3 className="size-3" aria-hidden="true" />
              Updated {formatRefreshedAt(summaryQuery.dataUpdatedAt)}
            </span>
          </>
        }
        actions={
          <>
            <div
              role="group"
              aria-label="Run metric time range"
              className="inline-flex rounded-[10px] border border-line bg-white p-0.5 shadow-[0_1px_1px_rgba(0,0,0,0.02)]"
            >
              {WINDOW_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-label={option.accessibleLabel}
                  aria-pressed={window === option.value}
                  onClick={() => setWindow(option.value)}
                  className={cn(
                    "rounded-[8px] px-3 py-1.5 text-[12px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20",
                    window === option.value
                      ? "bg-ink text-white shadow-sm"
                      : "text-ink-muted hover:bg-[#f5f5f7] hover:text-ink",
                  )}
                >
                  {option.label}
                </button>
              ))}
            </div>
            <Button variant="secondary" onClick={refresh} disabled={isRefreshing}>
              <RefreshCw className={cn(isRefreshing && "animate-spin")} aria-hidden="true" />
              {isRefreshing ? "Refreshing…" : "Refresh"}
            </Button>
          </>
        }
      />

      <div className="mt-6 space-y-5">
        {summaryError ? (
          <Card>
            <ErrorState
              title={operationsErrorTitle(summaryQuery.error)}
              description={summaryError.description}
              requestId={summaryError.requestId}
              onRetry={refresh}
            />
          </Card>
        ) : summaryQuery.isPending ? (
          <LoadingOverview />
        ) : summary ? (
          <>
            <section aria-label="Operations key performance indicators">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                <StatCard
                  label="Total Agents"
                  value={summary.agents.total}
                  detail="Current tenant state, all lifecycle states"
                  icon={Bot}
                />
                <StatCard
                  label="Active Agents"
                  value={summary.agents.active}
                  detail={`${summary.agents.draft} draft · ${summary.agents.disabled} disabled · ${summary.agents.archived} archived`}
                  icon={Activity}
                />
                <StatCard
                  label="Total Runs"
                  value={summary.runs.total}
                  detail={`${formatShortWindowLabel(window)} · queued and running included in volume`}
                  icon={Terminal}
                />
                <StatCard
                  label="Success Rate"
                  value={formatRate(summary.runs.success_rate)}
                  detail={
                    summary.runs.terminal_total === 0
                      ? "No terminal Runs in this window"
                      : `Succeeded / (Succeeded + Failed) · ${summary.runs.terminal_total} terminal Runs`
                  }
                  icon={Gauge}
                  action={
                    <p className="text-[11px] leading-4 text-ink-subtle">
                      Queued and running are excluded from the denominator.
                    </p>
                  }
                />
                <StatCard
                  label="Failed Runs"
                  value={summary.runs.failed}
                  detail="Includes Unknown Outcome and Before Dispatch Interrupted"
                  icon={AlertTriangle}
                />
                <StatCard
                  label="Unknown Outcome"
                  value={summary.runs.unknown_outcome}
                  detail="Included in Failed · requires investigation"
                  icon={ShieldAlert}
                  className="border-[#ecd9b0] bg-[#fffdf8]"
                />
              </div>
            </section>

            <SecondaryPulse summary={summary} />

            {isEmpty ? (
              <Card className="border-dashed">
                <EmptyState
                  icon={Bot}
                  title="No operations activity yet"
                  description="This tenant has no Agents or Runs. Counts are real zeroes; create an Agent to begin exercising the operations workflow."
                  action={
                    <Button asChild>
                      <Link to="/agents">
                        Open Agent Registry
                        <ArrowRight aria-hidden="true" />
                      </Link>
                    </Button>
                  }
                />
              </Card>
            ) : null}

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(320px,1fr)]">
              <TrendChart summary={summary} window={window} />
              <OperationalAttention summary={summary} />
            </div>

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(320px,1fr)]">
              <RecentRuns />
              <QuickNavigation />
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}
