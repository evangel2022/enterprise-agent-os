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
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation, useParams } from "react-router-dom";

import { ApiError, type ExecutionRun } from "@eaos/api-client";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ConfirmDialog,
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

import { usePermissions } from "../auth/permissions";
import { AgentEditForm } from "../components/agents/agent-edit-form";
import { AgentStatusBadge, RiskBadge } from "../components/agents/agent-badges";
import { AgentReasonForm } from "../components/agents/agent-reason-form";
import { RunDetailCard } from "../components/runs/run-detail-card";
import { agentTypeLabel } from "../features/agents/presentation";
import { fetchFreshUnknownOutcomeCheck } from "../features/runs/preflight";
import {
  createExecutionCommand,
  type ExecutionCommand,
} from "../features/runs/presentation";
import { useDocumentTitle } from "../hooks/use-document-title";
import { formatDate } from "../lib/format";
import { presentError } from "../lib/errors";
import {
  useAgentEventsQuery,
  useAgentLifecycleMutation,
  useAgentQuery,
  useAgentRunsQuery,
  useApiClient,
  useExecuteAgentMutation,
} from "../lib/queries";
import { useTenantContext } from "../tenants/tenant-context";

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
  return <RunDetailCard run={run} />;
}

function UserId({ value }: { value: string }) {
  return <code className="break-all font-mono text-[11px] text-ink-muted">{value}</code>;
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
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return <AgentDetailContent key={`${tenantId ?? "no-tenant"}:${agentId ?? "unknown"}`} />;
}

function AgentDetailContent() {
  const { agentId } = useParams<{ agentId: string }>();
  const location = useLocation();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  const permissions = usePermissions();
  const canReadEvents = permissions.has("audit:read");
  const api = useApiClient();
  const query = useAgentQuery(agentId);
  const eventsQuery = useAgentEventsQuery(agentId, { enabled: canReadEvents });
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
  const [pendingRiskExecution, setPendingRiskExecution] = useState<
    ExecutionCommand | undefined
  >(undefined);
  const [preflightChecking, setPreflightChecking] = useState(false);
  const preflightInFlight = useRef(false);
  const preflightController = useRef<AbortController | null>(null);
  const agent = query.data;
  useDocumentTitle(agent?.name ?? "Agent detail");
  const error = query.isError ? presentError(query.error) : undefined;
  const lifecycleError = lifecycle.isError ? presentError(lifecycle.error) : undefined;
  const isNotFound = query.error instanceof ApiError && query.error.status === 404;
  const created = Boolean((location.state as { created?: boolean } | null | undefined)?.created);
  const [showCreatedNotice, setShowCreatedNotice] = useState(created);
  const canActivate =
    (agent?.status === "draft" || agent?.status === "disabled") &&
    permissions.has("agent:activate");
  const canDisable =
    (agent?.status === "draft" || agent?.status === "active") &&
    permissions.has("agent:disable");
  const canEdit =
    Boolean(agent) && agent?.status !== "archived" && permissions.has("agent:update");
  const canArchive =
    (agent?.status === "draft" || agent?.status === "active" || agent?.status === "disabled") &&
    permissions.has("agent:archive");
  const canRestore = agent?.status === "archived" && permissions.has("agent:restore");
  const canExecute = agent?.status === "active" && permissions.has("agent:execute");
  const managementPermissions = [
    "agent:update",
    "agent:activate",
    "agent:disable",
    "agent:archive",
    "agent:restore",
    "agent:execute",
  ] as const;
  const hasManagementPermission = managementPermissions.some((permission) =>
    permissions.has(permission),
  );

  useEffect(() => {
    return () => {
      preflightController.current?.abort();
      preflightController.current = null;
      preflightInFlight.current = false;
    };
  }, [agentId, tenantId]);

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

  const transitionLifecycle = (action: "activate" | "disable") => {
    if (!agent) {
      return;
    }
    setShowCreatedNotice(false);
    setNotice(undefined);
    setSelectedRun(undefined);
    setExecutionOpen(false);
    execute.reset();
    lifecycle.reset();
    lifecycle.mutate({ agent, action });
  };

  const submitExecution = (command: ExecutionCommand) => {
    if (!agent) {
      return;
    }
    execute.mutate(
      {
        agent,
        input: { message: command.input },
        idempotencyKey: command.idempotencyKey,
      },
      {
        onSuccess: (run) => {
          setShowCreatedNotice(false);
          lifecycle.reset();
          setSelectedRun(run);
          setNotice(`Execution ${run.status}. Run ${run.id} · revision ${run.agent_revision}.`);
        },
      },
    );
  };

  const runExecution = () => {
    if (!agent || preflightInFlight.current) {
      return;
    }
    setExecutionInputError(undefined);
    const input = executionInput.trim();
    if (!input) {
      setExecutionInputError("Enter a message before executing.");
      return;
    }

    const command = createExecutionCommand(input);
    const controller = new AbortController();
    preflightInFlight.current = true;
    preflightController.current = controller;
    setPreflightChecking(true);

    void (async () => {
      try {
        const result = await fetchFreshUnknownOutcomeCheck(api, agent.id, {
          signal: controller.signal,
        });
        if (controller.signal.aborted) {
          return;
        }
        if (result.status === "incomplete") {
          setExecutionInputError(
            "无法确认历史执行状态。为避免重复业务操作，本次执行已阻止。请稍后重试检查。",
          );
          return;
        }
        if (result.status === "found") {
          setPendingRiskExecution(command);
          return;
        }
        submitExecution(command);
      } catch (error) {
        if (
          controller.signal.aborted ||
          (error instanceof DOMException && error.name === "AbortError")
        ) {
          return;
        }
        setExecutionInputError(
          "无法确认历史执行状态。为避免重复业务操作，本次执行已阻止。请稍后重试检查。",
        );
      } finally {
        if (!controller.signal.aborted) {
          preflightInFlight.current = false;
          setPreflightChecking(false);
        }
        if (preflightController.current === controller) {
          preflightController.current = null;
        }
      }
    })();
  };

  const confirmRiskExecution = () => {
    if (!pendingRiskExecution) {
      return;
    }
    const pending = pendingRiskExecution;
    setPendingRiskExecution(undefined);
    submitExecution(pending);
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
                    setShowCreatedNotice(false);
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
                  onClick={() => transitionLifecycle("activate")}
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
                  onClick={() => transitionLifecycle("disable")}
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
                    setShowCreatedNotice(false);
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
                    setShowCreatedNotice(false);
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
                    setShowCreatedNotice(false);
                    setNotice(undefined);
                    lifecycle.reset();
                    setExecutionOpen(true);
                  }}
                >
                  <Play aria-hidden="true" />
                  Execute
                </Button>
              ) : permissions.has("agent:execute") ? (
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
              ) : null}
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
        {created && showCreatedNotice ? (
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

        {!hasManagementPermission ? (
          <div className="rounded-[10px] border border-line bg-[#fafafa] px-3.5 py-3 text-[12px] leading-5 text-ink-muted">
            <span className="font-medium text-ink">Read-only access.</span> Your tenant role does not
            include Agent lifecycle or execution permissions
            {!canReadEvents ? "; lifecycle evidence also requires audit:read." : "."}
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
              {preflightChecking ? (
                <div
                  role="status"
                  data-testid="unknown-check-checking"
                  className="rounded-[10px] border border-line bg-[#fbfbfc] px-3 py-2.5 text-[12px] leading-5 text-ink-muted"
                >
                  正在检查该 Agent 的历史执行状态…
                </div>
              ) : null}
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
                <Button
                  onClick={runExecution}
                  disabled={execute.isPending || preflightChecking}
                >
                  <Terminal aria-hidden="true" />
                  {preflightChecking ? "Checking history…" : execute.isPending ? "Executing…" : "Run execution"}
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

        <ConfirmDialog
          open={pendingRiskExecution !== undefined}
          onOpenChange={(open) => {
            if (!open) {
              setPendingRiskExecution(undefined);
            }
          }}
          title="Previous execution outcome is unknown"
          description={
            <span className="space-y-2">
              <span className="block">
                A prior Run was interrupted after Provider dispatch. The external system may have
                received the request, but EAOS could not confirm the outcome.
              </span>
              <span className="block">
                Verify the external system before creating another execution. This action does not
                retry the previous Run automatically.
              </span>
            </span>
          }
          confirmLabel="Execute anyway"
          onConfirm={confirmRiskExecution}
          destructive
        />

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
                <TabsList
                  aria-label="Agent record sections"
                  className="h-auto min-h-9 max-w-full flex-wrap"
                >
                  <TabsTrigger value="overview">Overview</TabsTrigger>
                  <TabsTrigger value="runs">
                    Runs
                    <span className="ml-1.5 rounded-full bg-black/[0.05] px-1.5 text-[10px] tabular-nums">
                      {runs.length}
                    </span>
                  </TabsTrigger>
                  {canReadEvents ? (
                    <TabsTrigger value="events">
                      Lifecycle Evidence
                      <span className="ml-1.5 rounded-full bg-black/[0.05] px-1.5 text-[10px] tabular-nums">
                        {events.length}
                      </span>
                    </TabsTrigger>
                  ) : null}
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
                      <DetailField label="Created by">
                        <UserId value={agent.created_by} />
                      </DetailField>
                      <DetailField label="Updated by">
                        <UserId value={agent.updated_by} />
                      </DetailField>
                      <DetailField label="Created">{formatDate(agent.created_at)}</DetailField>
                      <DetailField label="Updated">{formatDate(agent.updated_at)}</DetailField>
                      <DetailField label="Archived">
                        {agent.archived_at ? formatDate(agent.archived_at) : "Not archived"}
                      </DetailField>
                      {agent.archived_by ? (
                        <DetailField label="Archived by">
                          <UserId value={agent.archived_by} />
                        </DetailField>
                      ) : null}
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
                        Lifecycle actions are authorized by the current tenant role. Agent lifecycle
                        records are available as evidence, but are not a complete compliance audit
                        log.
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

                {canReadEvents ? (
                  <TabsContent value="events">
                  <section aria-labelledby="agent-events-heading">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2
                          id="agent-events-heading"
                          className="text-[15px] font-semibold tracking-[-0.01em] text-ink"
                        >
                          Lifecycle Evidence
                        </h2>
                        <p className="mt-1 text-[12px] leading-5 text-ink-muted">
                          Append-only lifecycle records returned by the tenant API. These records
                          are lifecycle evidence, not a complete compliance audit log.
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
                              <p className="mt-1 break-all text-[10px] text-ink-subtle">
                                <span className="font-semibold">Actor User ID</span>{" "}
                                <code className="font-mono">{event.actor_user_id}</code>
                                {" · "}
                                <span className="font-semibold">Request</span>{" "}
                                <code className="font-mono">{event.request_id}</code>
                              </p>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}

                    {eventsQuery.data?.has_more ? (
                      <p className="mt-3 text-[11px] text-ink-subtle">
                        More lifecycle records are available from the API.
                      </p>
                    ) : null}
                  </section>
                  </TabsContent>
                ) : null}

                <TabsContent value="governance">
                  <EmptyState
                    icon={Shield}
                    title="No advanced governance bindings"
                    description="Approval workflow, advanced policy binding, and compliance audit are deferred. Lifecycle evidence is available in the Lifecycle Evidence tab."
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
                    { label: "Agent inventory", state: "Available", tone: "success" as const },
                    { label: "Agent registration", state: "Available", tone: "success" as const },
                    { label: "Agent lifecycle", state: "Available", tone: "success" as const },
                    { label: "Runtime execution", state: "Available", tone: "success" as const },
                    {
                      label: "Lifecycle evidence",
                      state: canReadEvents ? "Available" : "Restricted",
                      tone: canReadEvents ? ("success" as const) : ("neutral" as const),
                    },
                    { label: "Approval workflow", state: "Deferred", tone: "neutral" as const },
                    { label: "Advanced policy binding", state: "Deferred", tone: "neutral" as const },
                    { label: "Compliance audit", state: "Deferred", tone: "neutral" as const },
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
                  Lifecycle actions require tenant permission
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
