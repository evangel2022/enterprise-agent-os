import type { HTMLAttributes } from "react";

import { cn } from "../lib/utils";

export type StatusTone = "neutral" | "info" | "success" | "warning" | "danger" | "pending";

const toneStyles: Record<StatusTone, { badge: string; dot: string }> = {
  neutral: { badge: "border-line bg-[#f5f5f7] text-ink-muted", dot: "bg-[#8e8e93]" },
  info: { badge: "border-[#cfe5ff] bg-accent-soft text-accent", dot: "bg-accent" },
  success: { badge: "border-[#cfe8d7] bg-success-soft text-success", dot: "bg-success" },
  warning: { badge: "border-[#f2dfbd] bg-warning-soft text-warning", dot: "bg-warning" },
  danger: { badge: "border-[#f2d0c5] bg-danger-soft text-danger", dot: "bg-danger" },
  pending: { badge: "border-[#e4dff2] bg-[#f5f2fb] text-[#6e52a8]", dot: "bg-[#8567c9]" },
};

interface StatusBadgeProps extends HTMLAttributes<HTMLSpanElement> {
  label: string;
  tone?: StatusTone;
  showDot?: boolean;
}

export function StatusBadge({
  label,
  tone = "neutral",
  showDot = true,
  className,
  ...props
}: StatusBadgeProps) {
  const styles = toneStyles[tone];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize leading-4",
        styles.badge,
        className,
      )}
      {...props}
    >
      {showDot ? (
        <span aria-hidden="true" className={cn("size-[5px] shrink-0 rounded-full", styles.dot)} />
      ) : null}
      {label}
    </span>
  );
}
