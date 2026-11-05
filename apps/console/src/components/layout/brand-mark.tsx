import { Boxes } from "lucide-react";

import { cn } from "@eaos/ui";

interface BrandMarkProps {
  className?: string;
}

export function BrandMark({ className }: BrandMarkProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "flex size-8 shrink-0 items-center justify-center rounded-[9px] bg-accent text-white shadow-[0_1px_2px_rgba(0,80,170,0.24)]",
        className,
      )}
    >
      <Boxes className="size-[17px]" strokeWidth={1.8} />
    </span>
  );
}
