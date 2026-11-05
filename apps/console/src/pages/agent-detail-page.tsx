import {
  ArrowLeft,
  ArrowUpRight,
  Banknote,
  BookOpen,
  Bot,
  Check,
  Copy,
  Database,
  LockKeyhole,
  MessageSquare,
  Play,
  RefreshCw,
  Shield,
  Wrench,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";

import { ApiError, type ToolCategory } from "@eaos/api-client";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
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

import { AgentStatusBadge, RiskBadge, SeedDataBadge } from "../components/agents/agent-badges";
import { SeedInventoryNotice } from "../components/seed-inventory-notice";
import { toolCategoryLabel } from "../features/agents/presentation";
import { useDocumentTitle } from "../hooks/use-document-title";
import { formatDate } from "../lib/format";
import { presentError } from "../lib/errors";
import { useAgentQuery } from "../lib/queries";

const toolCategoryIcons: Record<ToolCategory, LucideIcon> = {
  knowledge: BookOpen,
  data: Database,
  communication: MessageSquare,
  productivity: Wrench,
  security: Shield,
  finance: Banknote,
};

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
  const query = useAgentQuery(agentId);
  const data = query.data;
  const agent = data?.agent;
  useDocumentTitle(agent?.name ?? "Agent detail");
  const error = query.isError ? presentError(query.error) : undefined;
  const isNotFound = query.error instanceof ApiError && query.error.status === 404;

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
              ? "This identifier is not part of the Phase 1-A seed inventory."
              : "The Console could not load this agent record."
          }
        />
        <Card className="mt-6">
          <ErrorState
            title={isNotFound ? "No matching seed record" : "Could not load agent record"}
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
          description={agent.summary}
          meta={
            <>
              <AgentStatusBadge status={agent.status} />
              <RiskBadge risk={agent.risk_level} />
              <SeedDataBadge />
              <span className="text-[11px] text-ink-subtle">
                {agent.owner} · v{agent.version}
              </span>
            </>
          }
          actions={
            <>
              <CopyIdButton agentId={agent.id} />
              <Tooltip>
                <TooltipTrigger asChild>
                  <span tabIndex={0} className="inline-flex rounded-[10px]">
                    <Button disabled aria-label="Run agent — not implemented in Phase 1-A">
                      <Play aria-hidden="true" />
                      Run
                    </Button>
                  </span>
                </TooltipTrigger>
                <TooltipContent>
                  Agent runtime execution is intentionally out of scope for Phase 1-A.
                </TooltipContent>
              </Tooltip>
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
        {data ? <SeedInventoryNotice notice={data.notice} /> : null}

        <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.8fr)]">
          <Card className="min-w-0">
            <CardContent className="p-5">
              <Tabs defaultValue="overview">
                <TabsList aria-label="Agent record sections">
                  <TabsTrigger value="overview">Overview</TabsTrigger>
                  <TabsTrigger value="tools">
                    Declared tools
                    <span className="ml-1.5 rounded-full bg-black/[0.05] px-1.5 text-[10px] tabular-nums">
                      {agent.declared_tools.length}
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
                      {agent.summary}
                    </p>

                    <dl className="mt-5 grid gap-2.5 sm:grid-cols-2">
                      <DetailField label="Owner">{agent.owner}</DetailField>
                      <DetailField label="Version">v{agent.version}</DetailField>
                      <DetailField label="Registered">
                        {formatDate(agent.registered_at)}
                      </DetailField>
                      <DetailField label="Last reviewed">
                        {formatDate(agent.last_reviewed_at)}
                      </DetailField>
                      <DetailField label="Data source">
                        Version-controlled seed manifest
                      </DetailField>
                      <DetailField label="Record access">Read-only</DetailField>
                    </dl>

                    <div className="mt-6">
                      <h3 className="text-[11px] font-semibold uppercase tracking-[0.07em] text-ink-subtle">
                        Tags
                      </h3>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {agent.tags.map((tag) => (
                          <Badge
                            key={tag}
                            variant="outline"
                            className="normal-case tracking-normal"
                          >
                            {tag}
                          </Badge>
                        ))}
                      </div>
                    </div>

                    <div className="mt-6 flex items-start gap-2.5 rounded-[10px] border border-line bg-[#fafafa] px-3.5 py-3">
                      <LockKeyhole
                        className="mt-0.5 size-3.5 shrink-0 text-ink-subtle"
                        strokeWidth={1.9}
                        aria-hidden="true"
                      />
                      <p className="text-[11px] leading-5 text-ink-muted">
                        This record demonstrates the governance information architecture. It is not
                        a deployed agent, and no execution, lifecycle transition, or policy decision
                        can be performed in Phase 1-A.
                      </p>
                    </div>
                  </section>
                </TabsContent>

                <TabsContent value="tools">
                  <section aria-labelledby="declared-tools-heading">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h2
                          id="declared-tools-heading"
                          className="text-[15px] font-semibold tracking-[-0.01em] text-ink"
                        >
                          Declared tool contracts
                        </h2>
                        <p className="mt-1 text-[12px] leading-5 text-ink-muted">
                          Declarations only. No MCP gateway, credential exchange, or execution path
                          is connected in Phase 1-A.
                        </p>
                      </div>
                      <StatusBadge label="Not connected" tone="warning" />
                    </div>

                    {agent.declared_tools.length === 0 ? (
                      <EmptyState
                        icon={Wrench}
                        title="No tools declared"
                        description="This seed record does not declare any tool contracts."
                        compact
                      />
                    ) : (
                      <ul className="mt-4 divide-y divide-line rounded-[11px] border border-line">
                        {agent.declared_tools.map((tool) => {
                          const Icon = toolCategoryIcons[tool.category];
                          return (
                            <li key={tool.name} className="flex gap-3 px-4 py-3.5">
                              <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-[9px] border border-line bg-[#fafafa] text-ink-muted">
                                <Icon className="size-4" strokeWidth={1.7} aria-hidden="true" />
                              </span>
                              <div className="min-w-0 flex-1">
                                <div className="flex flex-wrap items-center gap-2">
                                  <code className="font-mono text-[12px] font-medium text-ink">
                                    {tool.name}
                                  </code>
                                  <Badge variant="neutral" className="normal-case tracking-normal">
                                    {toolCategoryLabel[tool.category]}
                                  </Badge>
                                </div>
                                <p className="mt-1 text-[12px] leading-5 text-ink-muted">
                                  {tool.description}
                                </p>
                              </div>
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </section>
                </TabsContent>

                <TabsContent value="governance">
                  <EmptyState
                    icon={Shield}
                    title="No governance bindings"
                    description="Policy attachment, approval routing, runtime guardrails, and audit evidence are not implemented in Phase 1-A."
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
                  Seeded reference record
                </div>
                <div className="flex items-center gap-2 text-[11px] text-ink-subtle">
                  <LockKeyhole className="size-3.5" strokeWidth={1.8} aria-hidden="true" />
                  Read-only in Phase 1-A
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
