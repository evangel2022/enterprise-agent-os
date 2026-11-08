import {
  AlertTriangle,
  Archive,
  ArrowLeft,
  ArrowUpRight,
  Bot,
  Check,
  Clock3,
  Copy,
  LockKeyhole,
  Pencil,
  Play,
  RefreshCw,
  RotateCcw,
  Shield,
  Terminal,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useParams } from "react-router-dom";

import { ApiError, type ExecutionRun } from "@eaos/api-client";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Label,
  LoadingState,
  PageHeader,
  StatusBadge,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
  Tooltip,
  TooltipContent,
  TooltipTrigger,
  cn,
} from "@eaos/ui";

import { AgentEditForm } from "../components/agents/agent-edit-form";
import { AgentStatusBadge, RiskBadge } from "../components/agents/agent-badges";
import { AgentReasonForm } from "../components/agents/agent-reason-form";
import { agentTypeLabel } from "../features/agents/presentation";
import { useDocumentTitle } from "../hooks/use-document-title";
import { formatDate } from "../lib/format";
import { presentError } from "../lib/errors";
import {
  useAgentEventsQuery,
  useAgentLifecycleMutation,
  useAgentQuery,
  useAgentRunsQuery,
  useExecuteAgentMutation,
} from "../lib/queries";

function CopyIdButton({ agentId }: { agentId: string }) {
  const [status, setStatus] = useState<"idle" | "copied" | "error">("idle");

  useEffect(() => {
    if (status === "idle") {
      return;
    }
    const timer = window.setTimeout(() => setStatus("idle"), 2200);
    return () => window.clearTimeout(timer);
  }, [status]);

  const copyId = async () => {
    try {
      await navigator.clipboard.writeText(agentId);
      setStatus("copied");
    } catch {
      setStatus("error");
    }
  };

  return (
    <div className="inline-flex items-center gap-2">
      <Button variant="secondary" onClick={() => void copyId()}>
        {status === "copied" ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
        {status === "copied" ? "Copied" : "Copy record ID"}
      </Button>
      <span role="status" aria-live="polite" className="sr-only">
        {status === "copied"
          ? "Agent record identifier copied to the clipboard."
          : status === "error"
            ? "The identifier could not be copied."
            : ""}
      </span>
      {status === "error" ? (
        <span className="text-[11px] text-danger">Clipboard unavailable</span>
      ) : null}
    </div>
  );
}

function runtimeValue(value: unknown): string {
  return typeof value === "string" || typeof value === "number" ? String(value) : "—";
}

function RunResultCard({ run }: { run: ExecutionRun }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Run result</CardTitle>
        <p className="mt-1 break-all font-mono text-[11px] text-ink-subtle">{run.id}</p>
      </CardHeader>
      <CardContent className="space-y-4 pt-4">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge
            label={run.status}
            tone={
              run.status === "succeeded"
                ? "success"
                : run.status === "failed"
                  ? "danger"
                  : "neutral"
            }
          />
          <span className="text-[11px] text-ink-subtle">revision {run.agent_revision}</span>
          <span className="text-[11px] text-ink-subtle">
            {new Date(run.created_at).toLocaleString()}
          </span>
        </div>
        <div className="grid gap-2 text-[11px] text-ink-muted sm:grid-cols-2">
          <span>actor {run.actor_user_id}</span>
          <span>trace {run.trace_id}</span>
          <span>request {run.request_id}</span>
          <span>
            {run.completed_at
              ? `completed ${new Date(run.completed_at).toLocaleString()}`
              : "not completed"}
          </span>
          <span>provider {run.provider ?? "unknown"}</span>
          <span>model {run.model ?? "unknown"}</span>
          <span>
            tokens{" "}
            {run.total_tokens === null || run.total_tokens === undefined
              ? "not reported"
              : `${run.total_tokens} (${run.prompt_tokens ?? "?"} prompt / ${run.completion_tokens ?? "?"} completion)`}
          </span>
          <span>
            latency{" "}
            {run.latency_ms === null || run.latency_ms === undefined
              ? "not reported"
              : `${run.latency_ms} ms`}
          </span>
        </div>
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.07em] text-ink-subtle">
            Input
          </p>
          <pre className="mt-1 overflow-x-auto rounded-[10px] border border-line bg-[#fbfbfc] px-3 py-2 font-mono text-[11px] leading-5 text-ink-muted">
            {JSON.stringify(run.input, null, 2)}
          </pre>
        </div>
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.07em] text-ink-subtle">
            {run.error ? "Error" : "Output"}
          </p>
          <pre className="mt-1 overflow-x-auto rounded-[10px] border border-line bg-[#fbfbfc] px-3 py-2 font-mono text-[11px] leading-5 text-ink-muted">
            {JSON.stringify(run.error ?? run.output, null, 2)}
          </pre>
        </div>
      </CardContent>
    </Card>
  );
}

function DetailField({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="rounded-[10px] border border-line bg-[#fcfcfd] px-3 py-3">
      <dt className="text-[10px] font-semibold uppercase tracking-[0.07em] text-ink-subtle">
        {label}
      </dt>
      <dd className="mt-1.5 text-[13px] text-ink">{children}</dd>
    </div>
  );
}

export function AgentDetailPage() {
  const { agentId } = useParams<{ agentId: string }>();
  const location = useLocation();
  const query = useAgentQuery(agentId);
  const eventsQuery = useAgentEventsQuery(agentId);
  const runsQuery = useAgentRunsQuery(agentId);
  const lifecycle = useAgentLifecycleMutation();
  const execute = useExecuteAgentMutation();
  const [editing, setEditing] = useState(false);
  const [reasonAction, setReasonAction] = useState<"archive" | "restore" | null>(null);
  const [notice, setNotice] = useState<string | undefined>(undefined);
  const [executionOpen, setExecutionOpen] = useState(false);
  const [executionInput, setExecutionInput] = useState(
    "请用中文介绍 EAOS 的 Agent 治理、执行和审计能力。",
  );
  const [executionInputError, setExecutionInputError] = useState<string | undefined>(undefined);
  const [selectedRun, setSelectedRun] = useState<ExecutionRun | undefined>(undefined);
  const agent = query.data;
  useDocumentTitle(agent?.name ?? "Agent detail");
  const error = query.isError ? presentError(query.error) : undefined;
  const lifecycleError = lifecycle.isError ? presentError(lifecycle.error) : undefined;
  const isNotFound = query.error instanceof ApiError && query.error.status === 404;
  const created = Boolean((location.state as { created?: boolean } | null | undefined)?.created);
  const canActivate = agent?.status === "draft" || agent?.status === "disabled";
  const canDisable = agent?.status === "draft" || agent?.status === "active";
  const canEdit = Boolean(agent) && agent?.status !== "archived";
  const canArchive =
    agent?.status === "draft" || agent?.status === "active" || agent?.status === "disabled";
  const canRestore = agent?.status === "archived";
  const canExecute = agent?.status === "active";
  const completedAction = lifecycle.data ? lifecycle.variables?.action : undefined;
  const events = eventsQuery.data?.items ?? [];
  const runs = runsQuery.data?.items ?? [];
  const runtimeConfig =
    agent && typeof agent.config.runtime === "object" && agent.config.runtime !== null
      ? (agent.config.runtime as Record<string, unknown>)
      : undefined;

  const refreshAgent = () => {
    setEditing(false);
    setReasonAction(null);
    lifecycle.reset();
    void query.refetch();
  };

  const runExecution = () => {
    if (!agent) {
      return;
    }
    setExecutionInputError(undefined);
    if (!executionInput.trim()) {
      setExecutionInputError("Enter a message before executing.");
      return;
    }
    execute.mutate(
      { agent, input: { message: executionInput.trim() } },
      {
        onSuccess: (run) => {
          setSelectedRun(run);
          setNotice(`Execution ${run.status}. Run ${run.id} · revision ${run.agent_revision}.`);
        },
      },
    );
  };

  const executionError = execute.isError ? presentError(execute.error) : undefined;

  if (query.isPending) {
    return (
      <div>
        <BackLink />
        <Card className="mt-5">
          <LoadingState label="Loading agent record…" />
        </Card>
      </div>
    );
  }

  if (error || !agent) {
    return (
      <div>
        <BackLink />
        <PageHeader
          eyebrow="Agent detail"
          title={isNotFound ? "Agent not found" : "Agent record unavailable"}
          description={
            isNotFound
              ? "This identifier is not available in the current tenant."
              : "The Console could not load this agent record."
          }
        />
        <Card className="mt-6">
          <ErrorState
            title={isNotFound ? "No matching Agent" : "Could not load agent record"}
            description={error?.description ?? "The API returned an unexpected response."}
            requestId={error?.requestId}
            onRetry={isNotFound ? undefined : () => void query.refetch()}
          />
          <div className="flex justify-center pb-6">
            <Button asChild variant="secondary" size="sm">
              <Link to="/agents">Return to Agents</Link>
            </Button>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div>
      <BackLink />

      <div className="mt-4">
        <PageHeader
          eyebrow="Agent detail"
          title={agent.name}
          description={agent.description || "No description provided."}
          meta={
            <>
              <AgentStatusBadge status={agent.status} />
              <RiskBadge risk={agent.risk_level} />
              <Badge variant="outline" className="normal-case tracking-normal">
                {agentTypeLabel[agent.agent_type]}
              </Badge>
              <span className="text-[11px] text-ink-subtle">Revision {agent.revision}</span>
            </>
          }
          actions={
            <>
              {canEdit ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setNotice(undefined);
                    setReasonAction(null);
                    setEditing(true);
                  }}
                >
                  <Pencil aria-hidden="true" />
                  Edit
                </Button>
              ) : null}
              {canActivate ? (
                <Button
                  onClick={() => lifecycle.mutate({ agent, action: "activate" })}
                  disabled={lifecycle.isPending}
                >
                  {lifecycle.isPending && lifecycle.variables?.action === "activate"
                    ? "Activating…"
                    : "Activate"}
                </Button>
              ) : null}
              {canDisable ? (
                <Button
                  variant="secondary"
                  onClick={() => lifecycle.mutate({ agent, action: "disable" })}
                  disabled={lifecycle.isPending}
                >
                  {lifecycle.isPending && lifecycle.variables?.action === "disable"
                    ? "Disabling…"
                    : "Disable"}
                </Button>
              ) : null}
              {canArchive ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setEditing(false);
                    setNotice(undefined);
                    setReasonAction("archive");
                  }}
                >
                  <Archive aria-hidden="true" />
                  Archive
                </Button>
              ) : null}
              {canRestore ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setEditing(false);
                    setNotice(undefined);
                    setReasonAction("restore");
                  }}
                >
                  <RotateCcw aria-hidden="true" />
                  Restore
                </Button>
              ) : null}
              <CopyIdButton agentId={agent.id} />
              {canExecute ? (
                <Button
                  onClick={() => {
                    setNotice(undefined);
                    setExecutionOpen(true);
                  }}
                >
                  <Play aria-hidden="true" />
                  Execute
                </Button>
              ) : (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <span tabIndex={0} className="inline-flex rounded-[10px]">
                      <Button disabled aria-label="Execute agent — Agent is not active">
                        <Play aria-hidden="true" />
                        Execute
                      </Button>
                    </span>
                  </TooltipTrigger>
                  <TooltipContent>Only an active Agent can be executed.</TooltipContent>
                </Tooltip>
              )}
              <Button
                variant="ghost"
                size="icon"
                onClick={() => void query.refetch()}
                disabled={query.isFetching}
                aria-label="Refresh agent record"
              >
                <RefreshCw className={cn(query.isFetching && "animate-spin")} aria-hidden="true" />
              </Button>
            </>
          }
        />
      </div>

      <div className="mt-5 space-y-5">
        {created ? (
          <div
            role="status"
            className="rounded-[10px] border border-success/25 bg-success-soft px-3.5 py-3 text-[12px] leading-5 text-success"
          >
            Agent created successfully. The new draft is ready for lifecycle review.
          </div>
        ) : null}

        {completedAction ? (
          <div
            role="status"
            className="rounded-[10px] border border-success/25 bg-success-soft px-3.5 py-3 text-[12px] leading-5 text-success"
          >
            Agent {completedAction === "activate" ? "activated" : "disabled"} successfully. Current
            revision: {lifecycle.data?.revision}.
          </div>
        ) : null}

        {notice ? (
          <div
            role="status"
            className="rounded-[10px] border border-success/25 bg-success-soft px-3.5 py-3 text-[12px] leading-5 text-success"
          >
            {notice}
          </div>
        ) : null}

        {editing ? (
          <AgentEditForm
            agent={agent}
            onCancel={() => setEditing(false)}
            onRefresh={refreshAgent}
            onSaved={(updated) => {
              setEditing(false);
              setNotice(`Agent updated successfully. Current revision: ${updated.revision}.`);
            }}
          />
        ) : null}

        {reasonAction ? (
          <AgentReasonForm
            agent={agent}
            action={reasonAction}
            onCancel={() => setReasonAction(null)}
            onRefresh={refreshAgent}
            onSaved={(updated) => {
              setReasonAction(null);
              setNotice(
                `Agent ${reasonAction === "archive" ? "archived" : "restored"} successfully. Current revision: ${updated.revision}.`,
              );
            }}
          />
        ) : null}

        {executionOpen ? (
          <Card>
            <CardHeader>
              <CardTitle>Execute Agent</CardTitle>
              <p className="mt-1 text-[12px] text-ink-muted">
                Natural-language input · server-owned runtime · no client-side model calls.
              </p>
            </CardHeader>
            <CardContent className="space-y-3 pt-4">
              <Label htmlFor="execution-input">Message</Label>
              <textarea
                id="execution-input"
                value={executionInput}
                onChange={(event) => setExecutionInput(event.target.value)}
                className="min-h-[120px] w-full rounded-[10px] border border-line-strong bg-white px-3 py-2 text-[13px] leading-6 text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
              />
              {executionInputError ? (
                <p role="alert" className="text-[11px] text-danger">
                  {executionInputError}
                </p>
              ) : null}
              {executionError ? (
                <div
                  role="alert"
                  className="rounded-[10px] border border-danger/25 bg-danger-soft px-3 py-2.5 text-[12px] leading-5 text-danger"
                >
                  {executionError.description}
                  {executionError.requestId ? ` (Request ${executionError.requestId})` : ""}
                </div>
              ) : null}
              <div className="flex items-center gap-2">
                <Button onClick={runExecution} disabled={execute.isPending}>
                  <Terminal aria-hidden="true" />
                  {execute.isPending ? "Executing…" : "Run execution"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setExecutionOpen(false);
                    execute.reset();
                  }}
                >
                  Close
                </Button>
              </div>
            </CardContent>
          </Card>
        ) : null}

        {selectedRun ? <RunResultCard run={selectedRun} /> : null}

        {lifecycleError ? (
          <div
            role="alert"
            className="flex flex-wrap items-center gap-3 rounded-[10px] border border-danger/25 bg-danger-soft px-3.5 py-3 text-[12px] leading-5 text-danger"
          >
            <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
            <span className="min-w-0 flex-1">
              {lifecycle.error instanceof ApiError && lifecycle.error.status === 412
                ? "This Agent changed since it was loaded. Refresh before trying again."
                : lifecycleError.description}
              {lifecycleError.requestId ? ` (Request ${lifecycleError.requestId})` : ""}
            </span>
            <Button variant="secondary" size="sm" onClick={refreshAgent}>
              Refresh
            </Button>
          </div>
        ) : null}

        <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.8fr)]">
          <Card className="min-w-0">
            <CardContent className="p-5">
              <Tabs defaultValue="overview">
                <TabsList aria-label="Agent record sections">
                  <TabsTrigger value="overview">Overview</TabsTrigger>
                  <TabsTrigger value="runs">
                    Runs
                    <span className="ml-1.5 rounded-full bg-black/[0.05] px-1.5 text-[10px] tabular-nums">
                      {runs.length}
                    </span>
                  </TabsTrigger>
                  <TabsTrigger value="events">
                    Events
                    <span className="ml-1.5 rounded-full bg-black/[0.05] px-1.5 text-[10px] tabular-nums">
                      {events.length}
                    </span>
                  </TabsTrigger>
                  <TabsTrigger value="governance">Governance</TabsTrigger>
                </TabsList>

                <TabsContent value="overview">
                  <section aria-labelledby="record-summary">
                    <h2
                      id="record-summary"
                      className="text-[15px] font-semibold tracking-[-0.01em] text-ink"
                    >
                      Record summary
                    </h2>
                    <p className="mt-2 max-w-2xl text-[13px] leading-6 text-ink-muted">
                      {agent.description || "No description provided."}
                    </p>

                    <dl className="mt-5 grid gap-2.5 sm:grid-cols-2">
                      <DetailField label="Slug">{agent.slug}</DetailField>
                      <DetailField label="Type">{agentTypeLabel[agent.agent_type]}</DetailField>
                      <DetailField label="Revision">{agent.revision}</DetailField>
                      <DetailField label="Created">{formatDate(agent.created_at)}</DetailField>
                      <DetailField label="Updated">{formatDate(agent.updated_at)}</DetailField>
                      <DetailField label="Archived">
                        {agent.archived_at ? formatDate(agent.archived_at) : "Not archived"}
                      </DetailField>
                    </dl>

                    <div className="mt-6">
                      <h3 className="text-[11px] font-semibold uppercase tracking-[0.07em] text-ink-subtle">
                        Configuration
                      </h3>
                      <pre className="mt-2 overflow-x-auto rounded-[10px] border border-line bg-[#fbfbfc] px-3 py-3 font-mono text-[11px] leading-5 text-ink-muted">
                        {JSON.stringify(agent.config, null, 2)}
                      </pre>
                      {runtimeConfig ? (
                        <dl className="mt-3 grid gap-2 text-[11px] sm:grid-cols-2">
                          <div>
                            <dt className="text-ink-subtle">Provider</dt>
                            <dd className="mt-0.5 text-ink">
                              {runtimeValue(runtimeConfig.provider)}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-ink-subtle">Model</dt>
                            <dd className="mt-0.5 text-ink">
                              {runtimeValue(runtimeConfig.model)}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-ink-subtle">Temperature</dt>
                            <dd className="mt-0.5 text-ink">
                              {runtimeValue(runtimeConfig.temperature)}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-ink-subtle">Max tokens</dt>
                            <dd className="mt-0.5 text-ink">
                              {runtimeValue(runtimeConfig.max_tokens)}
                            </dd>
                          </div>
                          <div>
                            <dt className="text-ink-subtle">Thinking</dt>
                            <dd className="mt-0.5 text-ink">
                              {runtimeConfig.thinking ? "enabled" : "disabled"}
                            </dd>
                          </div>
                          <div className="sm:col-span-2">
                            <dt className="text-ink-subtle">System prompt</dt>
                            <dd className="mt-0.5 text-ink">
                              {runtimeValue(runtimeConfig.system_prompt)}
                            </dd>
                          </div>
                        </dl>
                      ) : null}
                    </div>

                    <div className="mt-6 flex items-start gap-2.5 rounded-[10px] border border-line bg-[#fafafa] px-3.5 py-3">
                      <LockKeyhole
                        className="mt-0.5 size-3.5 shrink-0 text-ink-subtle"
                        strokeWidth={1.9}
                        aria-hidden="true"
                      />
                      <p className="text-[11px] leading-5 text-ink-muted">
                        This Agent is read-only in the current Console. Creation, lifecycle
                        transitions, and execution are not implemented.
                      </p>
                    </div>
                  </section>
                </TabsContent>

                <TabsContent value="runs">
                  <section aria-labelledby="agent-runs-heading">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2
                          id="agent-runs-heading"
                          className="text-[15px] font-semibold tracking-[-0.01em] text-ink"
                        >
                          Execution history
                        </h2>
                        <p className="mt-1 text-[12px] leading-5 text-ink-muted">
                          Persisted runs for this Agent and tenant.
                        </p>
                      </div>
                      <StatusBadge label="agent:read" tone="neutral" showDot={false} />
                    </div>

                    {runsQuery.isPending ? (
                      <LoadingState label="Loading execution history…" />
                    ) : runsQuery.isError ? (
                      <ErrorState
                        title="Execution history could not be loaded"
                        description={presentError(runsQuery.error).description}
                        requestId={
                          runsQuery.error instanceof ApiError
                            ? runsQuery.error.requestId
                            : undefined
                        }
                        onRetry={() => void runsQuery.refetch()}
                      />
                    ) : runs.length === 0 ? (
                      <EmptyState
                        icon={Terminal}
                        title="No executions yet"
                        description="Execute this active Agent to create the first persisted run."
                        compact
                      />
                    ) : (
                      <ul className="mt-4 divide-y divide-line rounded-[11px] border border-line">
                        {runs.map((run) => (
                          <li key={run.id}>
                            <button
                              type="button"
                              onClick={() => setSelectedRun(run)}
                              className="flex w-full items-center gap-3 px-4 py-3.5 text-left transition-colors hover:bg-[#fafafa] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
                            >
                              <span className="flex size-8 shrink-0 items-center justify-center rounded-[9px] border border-line bg-[#fafafa] text-ink-muted">
                                <Terminal className="size-4" aria-hidden="true" />
                              </span>
                              <span className="min-w-0 flex-1">
                                <span className="flex flex-wrap items-center gap-2">
                                  <StatusBadge
                                    label={run.status}
                                    tone={
                                      run.status === "succeeded"
                                        ? "success"
                                        : run.status === "failed"
                                          ? "danger"
                                          : "neutral"
                                    }
                                  />
                                  <span className="text-[11px] text-ink-subtle">
                                    revision {run.agent_revision}
                                  </span>
                                </span>
                                <span className="mt-1 block truncate font-mono text-[10px] text-ink-subtle">
                                  {run.id} · {new Date(run.created_at).toLocaleString()}
                                </span>
                              </span>
                              <ArrowUpRight
                                className="size-4 shrink-0 text-ink-subtle"
                                aria-hidden="true"
                              />
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                    {runsQuery.data?.has_more ? (
                      <p className="mt-3 text-[11px] text-ink-subtle">
                        More executions are available from the API.
                      </p>
                    ) : null}
                  </section>
                </TabsContent>

                <TabsContent value="events">
                  <section aria-labelledby="agent-events-heading">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2
                          id="agent-events-heading"
                          className="text-[15px] font-semibold tracking-[-0.01em] text-ink"
                        >
                          Event timeline
                        </h2>
                        <p className="mt-1 text-[12px] leading-5 text-ink-muted">
                          Append-only audit events returned by the tenant API.
                        </p>
                      </div>
                      <StatusBadge label="audit:read" tone="neutral" showDot={false} />
                    </div>

                    {eventsQuery.isPending ? (
                      <LoadingState label="Loading Agent events…" />
                    ) : eventsQuery.isError ? (
                      <ErrorState
                        title="Agent events could not be loaded"
                        description={
                          eventsQuery.error instanceof ApiError && eventsQuery.error.status === 403
                            ? "Your tenant role does not include audit:read permission."
                            : presentError(eventsQuery.error).description
                        }
                        requestId={
                          eventsQuery.error instanceof ApiError
                            ? eventsQuery.error.requestId
                            : undefined
                        }
                        onRetry={() => void eventsQuery.refetch()}
                      />
                    ) : events.length === 0 ? (
                      <EmptyState
                        icon={Clock3}
                        title="No Agent events"
                        description="The API returned an empty event timeline for this Agent."
                        compact
                      />
                    ) : (
                      <ul className="mt-4 divide-y divide-line rounded-[11px] border border-line">
                        {events.map((event) => (
                          <li key={event.id} className="flex gap-3 px-4 py-3.5">
                            <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-[#fafafa] text-ink-subtle">
                              <Clock3 className="size-3.5" aria-hidden="true" />
                            </span>
                            <div className="min-w-0 flex-1">
                              <div className="flex flex-wrap items-center gap-2">
                                <Badge variant="outline" className="normal-case tracking-normal">
                                  {event.action}
                                </Badge>
                                <span className="text-[11px] text-ink-subtle">
                                  revision {event.revision}
                                </span>
                                <span className="text-[11px] text-ink-subtle">
                                  {new Date(event.occurred_at).toLocaleString()}
                                </span>
                              </div>
                              <p className="mt-1 text-[12px] leading-5 text-ink-muted">
                                {event.from_status ?? "—"} → {event.to_status ?? "—"}
                                {event.reason ? ` · ${event.reason}` : ""}
                              </p>
                              <p className="mt-1 break-all font-mono text-[10px] text-ink-subtle">
                                actor {event.actor_user_id} · request {event.request_id}
                              </p>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}

                    {eventsQuery.data?.has_more ? (
                      <p className="mt-3 text-[11px] text-ink-subtle">
                        More events are available from the API.
                      </p>
                    ) : null}
                  </section>
                </TabsContent>

                <TabsContent value="governance">
                  <EmptyState
                    icon={Shield}
                    title="No governance bindings"
                    description="Policy attachment, approval routing, runtime guardrails, and audit evidence are not implemented in this stage."
                    compact
                    action={
                      <Button asChild variant="secondary" size="sm">
                        <Link to="/policies">
                          View Policies status
                          <ArrowUpRight aria-hidden="true" />
                        </Link>
                      </Button>
                    }
                  />
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>

          <div className="space-y-5">
            <Card>
              <CardHeader>
                <CardTitle>Availability</CardTitle>
              </CardHeader>
              <CardContent className="pt-4">
                <ul className="space-y-3">
                  {[
                    { label: "Inventory read", state: "Available", tone: "success" as const },
                    { label: "Runtime execution", state: "Deferred", tone: "neutral" as const },
                    { label: "Policy binding", state: "Deferred", tone: "neutral" as const },
                    { label: "Approval routing", state: "Deferred", tone: "neutral" as const },
                    { label: "Audit evidence", state: "Deferred", tone: "neutral" as const },
                  ].map((capability) => (
                    <li
                      key={capability.label}
                      className="flex items-center justify-between gap-3 text-[12px]"
                    >
                      <span className="text-ink-muted">{capability.label}</span>
                      <StatusBadge
                        label={capability.state}
                        tone={capability.tone}
                        showDot={false}
                      />
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Record identity</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 pt-4">
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-[0.07em] text-ink-subtle">
                    Agent ID
                  </p>
                  <code className="mt-1.5 block break-all rounded-lg border border-line bg-[#fafafa] px-2.5 py-2 font-mono text-[11px] text-ink-muted">
                    {agent.id}
                  </code>
                </div>
                <div className="flex items-center gap-2 text-[11px] text-ink-subtle">
                  <Bot className="size-3.5" strokeWidth={1.8} aria-hidden="true" />
                  Tenant-scoped API record
                </div>
                <div className="flex items-center gap-2 text-[11px] text-ink-subtle">
                  <LockKeyhole className="size-3.5" strokeWidth={1.8} aria-hidden="true" />
                  Read-only in Console
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}

function BackLink() {
  return (
    <Link
      to="/agents"
      className="inline-flex items-center gap-1.5 rounded-md text-[12px] font-medium text-ink-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
    >
      <ArrowLeft className="size-3.5" aria-hidden="true" />
      All agents
    </Link>
  );
}
