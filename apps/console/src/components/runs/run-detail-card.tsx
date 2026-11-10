import type { ExecutionRun } from "@eaos/api-client";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@eaos/ui";

import {
  formatRunDateTime,
  formatRunDuration,
  runStatusView,
} from "../../features/runs/presentation";
import { RunOutcomeNotice, RunStatusLabel } from "./run-outcome";

interface RunDetailCardProps {
  run: ExecutionRun;
  agentName?: string | undefined;
}

export function RunDetailCard({ run, agentName }: RunDetailCardProps) {
  const status = runStatusView(run);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Run result</CardTitle>
        <p className="mt-1 break-all font-mono text-[11px] text-ink-subtle">{run.id}</p>
      </CardHeader>
      <CardContent className="space-y-4 pt-4">
        <RunOutcomeNotice run={run} />
        <div className="flex flex-wrap items-center gap-2">
          <RunStatusLabel run={run} />
          <span className="text-[11px] text-ink-subtle">revision {run.agent_revision}</span>
          <span className="text-[11px] text-ink-subtle">
            {formatRunDateTime(run.created_at)}
          </span>
        </div>
        <dl className="grid gap-2 text-[11px] text-ink-muted sm:grid-cols-2">
          <div>
            <dt className="text-ink-subtle">Agent</dt>
            <dd className="mt-0.5 break-all">{agentName ?? run.agent_id}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Actor</dt>
            <dd className="mt-0.5 break-all">{run.actor_user_id}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Created</dt>
            <dd className="mt-0.5">{formatRunDateTime(run.created_at)}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Started</dt>
            <dd className="mt-0.5">{formatRunDateTime(run.started_at)}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Completed</dt>
            <dd className="mt-0.5">{formatRunDateTime(run.completed_at)}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Duration</dt>
            <dd className="mt-0.5">{formatRunDuration(run)}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Request ID</dt>
            <dd className="mt-0.5 break-all">{run.request_id}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Trace ID</dt>
            <dd className="mt-0.5 break-all">{run.trace_id}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Provider</dt>
            <dd className="mt-0.5">{run.provider ?? "unknown"}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Model</dt>
            <dd className="mt-0.5">{run.model ?? "unknown"}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Tokens</dt>
            <dd className="mt-0.5">
              {run.total_tokens === null || run.total_tokens === undefined
                ? "Not reported"
                : `${String(run.total_tokens)} (${String(run.prompt_tokens ?? "?")} prompt / ${String(
                    run.completion_tokens ?? "?",
                  )} completion)`}
            </dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Status detail</dt>
            <dd className="mt-0.5">
              {status.isUnknownOutcome
                ? "Provider outcome cannot be confirmed"
                : status.isBeforeDispatch
                  ? "Interrupted before Provider dispatch"
                  : run.status}
            </dd>
          </div>
        </dl>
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
