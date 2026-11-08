import { ArrowUpRight, Bot, Terminal } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import type { ExecutionRun } from "@eaos/api-client";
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
} from "@eaos/ui";

import { AgentStatusBadge, RiskBadge } from "../components/agents/agent-badges";
import { useDocumentTitle } from "../hooks/use-document-title";
import { presentError } from "../lib/errors";
import { useAgentRunsQuery, useAgentsQuery } from "../lib/queries";

function runTone(status: ExecutionRun["status"]) {
  return status === "succeeded" ? "success" : status === "failed" ? "danger" : "neutral";
}

function RunDetail({ run }: { run: ExecutionRun }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Run detail</CardTitle>
        <p className="mt-1 break-all font-mono text-[11px] text-ink-subtle">{run.id}</p>
      </CardHeader>
      <CardContent className="space-y-3 pt-4 text-[12px]">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge label={run.status} tone={runTone(run.status)} />
          <span className="text-ink-subtle">revision {run.agent_revision}</span>
          <span className="text-ink-subtle">{new Date(run.created_at).toLocaleString()}</span>
        </div>
        <p className="break-all font-mono text-[10px] text-ink-subtle">
          actor {run.actor_user_id} · trace {run.trace_id} · request {run.request_id}
        </p>
        <p className="text-[11px] text-ink-muted">
          provider {run.provider ?? "unknown"} · model {run.model ?? "unknown"} · tokens{" "}
          {run.total_tokens ?? "not reported"} · latency {run.latency_ms ?? "not reported"} ms
        </p>
        <pre className="overflow-x-auto rounded-[10px] border border-line bg-[#fbfbfc] px-3 py-2 font-mono text-[11px] leading-5 text-ink-muted">
          {JSON.stringify(run.output ?? run.error, null, 2)}
        </pre>
      </CardContent>
    </Card>
  );
}

export function RunsTracesPage() {
  useDocumentTitle("Runs & Traces");
  const agentsQuery = useAgentsQuery();
  const [preferredAgentId, setPreferredAgentId] = useState<string | undefined>(undefined);
  const [selectedRun, setSelectedRun] = useState<ExecutionRun | undefined>(undefined);
  const agents = agentsQuery.data?.pages.flatMap((page) => page.items) ?? [];
  const agent = agents.find((item) => item.id === preferredAgentId) ?? agents[0];
  const runsQuery = useAgentRunsQuery(agent?.id);
  const runs = runsQuery.data?.items ?? [];

  return (
    <div>
      <PageHeader
        eyebrow="Operations"
        title="Runs & Traces"
        description="Inspect persisted Agent executions and their results for the selected tenant. Run history is tenant and Agent scoped."
        meta={
          <>
            <Badge variant="accent">Deterministic runtime</Badge>
            <span className="text-[11px] text-ink-subtle">No LLM or external tools</span>
          </>
        }
      />

      <div className="mt-6 space-y-5">
        {agentsQuery.isPending ? (
          <Card>
            <LoadingState label="Loading Agents…" />
          </Card>
        ) : agentsQuery.isError ? (
          <Card>
            <ErrorState
              title="Agents could not be loaded"
              description={presentError(agentsQuery.error).description}
              onRetry={() => void agentsQuery.refetch()}
            />
          </Card>
        ) : agents.length === 0 ? (
          <Card>
            <EmptyState
              icon={Bot}
              title="No Agents available"
              description="Create an Agent before inspecting execution history."
              action={
                <Button asChild variant="secondary" size="sm">
                  <Link to="/agents">Open Agents</Link>
                </Button>
              }
            />
          </Card>
        ) : (
          <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1.2fr)_minmax(320px,0.8fr)]">
            <div className="space-y-5">
              <Card>
                <CardHeader>
                  <CardTitle>Execution history</CardTitle>
                  <p className="mt-1 text-[12px] text-ink-muted">
                    Persisted runs for the selected Agent.
                  </p>
                </CardHeader>
                <CardContent className="space-y-4 pt-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <label htmlFor="run-agent" className="text-[11px] font-medium text-ink-muted">
                      Agent
                    </label>
                    <select
                      id="run-agent"
                      aria-label="Agent for execution history"
                      value={agent?.id ?? ""}
                      onChange={(event) => {
                        setPreferredAgentId(event.target.value);
                        setSelectedRun(undefined);
                      }}
                      className="h-9 min-w-[220px] rounded-[10px] border border-line-strong bg-white px-3 text-sm text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
                    >
                      {agents.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name}
                        </option>
                      ))}
                    </select>
                    {agent ? (
                      <Button asChild variant="ghost" size="sm">
                        <Link to={`/agents/${agent.id}`}>
                          Open Agent
                          <ArrowUpRight aria-hidden="true" />
                        </Link>
                      </Button>
                    ) : null}
                  </div>

                  {agent ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <AgentStatusBadge status={agent.status} />
                      <RiskBadge risk={agent.risk_level} />
                      <span className="text-[11px] text-ink-subtle">revision {agent.revision}</span>
                    </div>
                  ) : null}

                  {runsQuery.isPending ? (
                    <LoadingState label="Loading runs…" />
                  ) : runsQuery.isError ? (
                    <ErrorState
                      title="Runs could not be loaded"
                      description={presentError(runsQuery.error).description}
                      requestId={
                        runsQuery.error instanceof Error && "requestId" in runsQuery.error
                          ? (runsQuery.error as { requestId?: string }).requestId
                          : undefined
                      }
                      onRetry={() => void runsQuery.refetch()}
                    />
                  ) : runs.length === 0 ? (
                    <EmptyState
                      icon={Terminal}
                      title="No runs yet"
                      description="Execute this Agent from its detail page to create the first persisted run."
                      compact
                    />
                  ) : (
                    <ul className="divide-y divide-line rounded-[11px] border border-line">
                      {runs.map((run) => (
                        <li key={run.id}>
                          <button
                            type="button"
                            onClick={() => setSelectedRun(run)}
                            className="flex w-full items-center gap-3 px-4 py-3.5 text-left transition-colors hover:bg-[#fafafa] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
                          >
                            <Terminal
                              className="size-4 shrink-0 text-ink-subtle"
                              aria-hidden="true"
                            />
                            <span className="min-w-0 flex-1">
                              <span className="flex flex-wrap items-center gap-2">
                                <StatusBadge label={run.status} tone={runTone(run.status)} />
                                <span className="text-[11px] text-ink-subtle">
                                  revision {run.agent_revision}
                                </span>
                              </span>
                              <span className="mt-1 block truncate font-mono text-[10px] text-ink-subtle">
                                {run.id} · {new Date(run.created_at).toLocaleString()}
                              </span>
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                  {runsQuery.data?.has_more ? (
                    <p className="text-[11px] text-ink-subtle">
                      More runs are available from the paginated API.
                    </p>
                  ) : null}
                </CardContent>
              </Card>
            </div>
            <div>
              {selectedRun ? (
                <RunDetail run={selectedRun} />
              ) : (
                <Card>
                  <CardContent className="p-6">
                    <EmptyState
                      icon={Terminal}
                      title="Select a run"
                      description="Choose a persisted run to inspect its output, error, actor, trace, and revision."
                      compact
                    />
                  </CardContent>
                </Card>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
