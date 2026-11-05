import { LoaderCircle } from "lucide-react";

import { cn } from "../lib/utils";

interface LoadingStateProps {
  label?: string;
  className?: string;
  compact?: boolean;
}

export function LoadingState({
  label = "Loading…",
  className,
  compact = false,
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "flex flex-col items-center justify-center gap-3 text-center",
        compact ? "py-8" : "py-16",
        className,
      )}
    >
      <LoaderCircle
        className="size-5 animate-spin text-accent"
        strokeWidth={2}
        aria-hidden="true"
      />
      <p className="text-[13px] font-medium text-ink-muted">{label}</p>
      <span className="sr-only">Please wait</span>
    </div>
  );
}
