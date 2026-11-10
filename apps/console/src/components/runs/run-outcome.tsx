import { AlertTriangle } from "lucide-react";

import type { ExecutionRun } from "@eaos/api-client";
import { cn } from "@eaos/ui";

import {
  hasInterruptedBeforeDispatch,
  hasUnknownOutcome,
  runStatusView,
} from "../../features/runs/presentation";

export function RunOutcomeNotice({ run }: { run: ExecutionRun }) {
  const view = runStatusView(run);
  if (view.isUnknownOutcome) {
    return (
      <div
        role="alert"
        data-testid="run-outcome-unknown"
        className="rounded-[10px] border border-warning/30 bg-warning-soft px-3.5 py-3 text-[12px] leading-5 text-warning"
      >
        <p className="font-semibold">执行结果未知</p>
        <p className="mt-1">
          系统在 Provider 派发之后发生中断。外部系统可能已经收到请求，但 EAOS 未能确认最终结果。
        </p>
        <p className="mt-1">请先核查外部业务系统状态，再决定是否重新执行。</p>
      </div>
    );
  }
  if (view.isBeforeDispatch) {
    return (
      <div
        role="status"
        data-testid="run-outcome-before-dispatch"
        className="rounded-[10px] border border-warning/30 bg-warning-soft px-3.5 py-3 text-[12px] leading-5 text-warning"
      >
        <p className="font-semibold">执行已中断，确认尚未派发给 Provider。</p>
        <p className="mt-1">可以主动重新发起执行；Console 不会自动重试。</p>
      </div>
    );
  }
  return null;
}

export function RunStatusLabel({ run, className }: { run: ExecutionRun; className?: string }) {
  const view = runStatusView(run);
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-4",
        view.isUnknownOutcome || view.isBeforeDispatch
          ? "border-warning/30 bg-warning-soft text-warning"
          : view.tone === "success"
            ? "border-success/25 bg-success-soft text-success"
            : view.tone === "danger"
              ? "border-danger/25 bg-danger-soft text-danger"
              : view.tone === "info"
                ? "border-accent/20 bg-accent-soft text-accent"
                : "border-line bg-[#f5f5f7] text-ink-muted",
        className,
      )}
    >
      <span
        aria-hidden="true"
        className={cn(
          "size-[5px] rounded-full",
          view.isUnknownOutcome || view.isBeforeDispatch
            ? "bg-warning"
            : view.tone === "success"
              ? "bg-success"
              : view.tone === "danger"
                ? "bg-danger"
                : view.tone === "info"
                  ? "bg-accent"
                  : "bg-ink-subtle",
        )}
      />
      {view.label}
    </span>
  );
}

export function hasUnknownRun(runs: ExecutionRun[]): boolean {
  return runs.some((run) => hasUnknownOutcome(run));
}

export function hasBeforeDispatchRun(runs: ExecutionRun[]): boolean {
  return runs.some((run) => hasInterruptedBeforeDispatch(run));
}

export { AlertTriangle };
