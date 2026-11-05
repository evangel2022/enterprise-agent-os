import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "../lib/utils";

interface StatCardProps {
  label: string;
  value: string | number;
  detail?: string;
  icon?: LucideIcon;
  action?: ReactNode;
  className?: string;
}

export function StatCard({ label, value, detail, icon: Icon, action, className }: StatCardProps) {
  return (
    <section
      className={cn(
        "relative flex min-h-[132px] flex-col justify-between overflow-hidden rounded-card border border-line bg-white p-5 shadow-card",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <p className="text-[12px] font-medium tracking-[0.01em] text-ink-muted">{label}</p>
        {Icon ? (
          <span className="flex size-7 items-center justify-center rounded-lg bg-[#f5f5f7] text-ink-subtle">
            <Icon className="size-[15px]" strokeWidth={1.8} aria-hidden="true" />
          </span>
        ) : null}
      </div>
      <div className="mt-5">
        <p className="text-[28px] font-semibold leading-none tracking-[-0.035em] tabular-nums text-ink">
          {value}
        </p>
        {detail ? <p className="mt-2 text-[12px] leading-4 text-ink-subtle">{detail}</p> : null}
      </div>
      {action ? <div className="mt-3">{action}</div> : null}
    </section>
  );
}
