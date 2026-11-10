import type { ExecutionRun } from "@eaos/api-client";
import type { StatusTone } from "@eaos/ui";

export const INTERRUPTED_BEFORE_DISPATCH = "execution_interrupted_before_dispatch";
export const INTERRUPTED_OUTCOME_UNKNOWN = "execution_interrupted_outcome_unknown";

export interface RunStatusView {
  label: string;
  tone: StatusTone;
  isUnknownOutcome: boolean;
  isBeforeDispatch: boolean;
}

export function runStatusView(run: ExecutionRun): RunStatusView {
  const code = run.error?.code;
  if (code === INTERRUPTED_OUTCOME_UNKNOWN) {
    return {
      label: "Outcome unknown",
      tone: "warning",
      isUnknownOutcome: true,
      isBeforeDispatch: false,
    };
  }
  if (code === INTERRUPTED_BEFORE_DISPATCH) {
    return {
      label: "Interrupted before dispatch",
      tone: "warning",
      isUnknownOutcome: false,
      isBeforeDispatch: true,
    };
  }
  if (run.status === "succeeded") {
    return { label: "Succeeded", tone: "success", isUnknownOutcome: false, isBeforeDispatch: false };
  }
  if (run.status === "failed") {
    return { label: "Failed", tone: "danger", isUnknownOutcome: false, isBeforeDispatch: false };
  }
  if (run.status === "running") {
    return { label: "Running", tone: "info", isUnknownOutcome: false, isBeforeDispatch: false };
  }
  return { label: "Queued", tone: "pending", isUnknownOutcome: false, isBeforeDispatch: false };
}

export function hasUnknownOutcome(run: ExecutionRun): boolean {
  return run.error?.code === INTERRUPTED_OUTCOME_UNKNOWN;
}

export function hasInterruptedBeforeDispatch(run: ExecutionRun): boolean {
  return run.error?.code === INTERRUPTED_BEFORE_DISPATCH;
}

export function shortRunId(runId: string): string {
  return runId.length > 12 ? runId.slice(0, 8) : runId;
}

export function formatRunDateTime(value: string | null): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unknown" : date.toLocaleString();
}

export function formatRunDuration(run: ExecutionRun): string {
  if (run.started_at && run.completed_at) {
    const elapsed = new Date(run.completed_at).getTime() - new Date(run.started_at).getTime();
    if (Number.isFinite(elapsed) && elapsed >= 0) {
      return elapsed < 1000 ? `${String(Math.round(elapsed))} ms` : `${(elapsed / 1000).toFixed(1)} s`;
    }
  }
  return run.latency_ms === null || run.latency_ms === undefined
    ? "—"
    : `${String(run.latency_ms)} ms`;
}

export function createIdempotencyKey(): string {
  return crypto.randomUUID();
}

export interface ExecutionCommand {
  input: string;
  idempotencyKey: string;
}

export function createExecutionCommand(input: string): ExecutionCommand {
  return { input, idempotencyKey: createIdempotencyKey() };
}
