import { Info } from "lucide-react";

import { SeedDataBadge } from "./agents/agent-badges";

interface SeedInventoryNoticeProps {
  notice: string;
}

export function SeedInventoryNotice({ notice }: SeedInventoryNoticeProps) {
  return (
    <aside
      role="note"
      aria-label="Data source notice"
      className="flex items-start gap-3 rounded-[12px] border border-line bg-white px-4 py-3 shadow-[0_1px_1px_rgba(0,0,0,0.02)]"
    >
      <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-accent-soft text-accent">
        <Info className="size-3.5" strokeWidth={2} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[12px] font-semibold text-ink">Read-only Phase 1-A inventory</p>
        <p className="mt-0.5 text-[12px] leading-5 text-ink-muted">{notice}</p>
      </div>
      <div className="hidden shrink-0 sm:block">
        <SeedDataBadge />
      </div>
    </aside>
  );
}
