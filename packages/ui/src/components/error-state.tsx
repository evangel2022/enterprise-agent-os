import { AlertTriangle, RotateCw } from "lucide-react";

import { Button } from "./button";
import { cn } from "../lib/utils";

interface ErrorStateProps {
  title?: string;
  description?: string;
  onRetry?: (() => void) | undefined;
  requestId?: string | undefined;
  className?: string;
  compact?: boolean;
}

export function ErrorState({
  title = "Something didn’t load",
  description = "The Console could not reach this data. Check the API connection and try again.",
  onRetry,
  requestId,
  className,
  compact = false,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center px-6 text-center",
        compact ? "py-8" : "py-14",
        className,
      )}
    >
      <div className="flex size-11 items-center justify-center rounded-[13px] border border-[#f2d0c5] bg-danger-soft text-danger">
        <AlertTriangle className="size-5" strokeWidth={1.8} aria-hidden="true" />
      </div>
      <h3 className="mt-4 text-[15px] font-semibold tracking-[-0.01em] text-ink">{title}</h3>
      <p className="mt-1.5 max-w-md text-[13px] leading-5 text-ink-muted">{description}</p>
      {requestId ? (
        <p className="mt-2 font-mono text-[11px] text-ink-subtle">Request {requestId}</p>
      ) : null}
      {onRetry ? (
        <Button variant="secondary" size="sm" className="mt-5" onClick={onRetry}>
          <RotateCw aria-hidden="true" />
          Try again
        </Button>
      ) : null}
    </div>
  );
}
