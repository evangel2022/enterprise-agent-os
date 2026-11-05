import { cva, type VariantProps } from "class-variance-authority";
import type { HTMLAttributes } from "react";

import { cn } from "../lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-4",
  {
    variants: {
      variant: {
        neutral: "border-line bg-[#f5f5f7] text-ink-muted",
        accent: "border-[#cfe5ff] bg-accent-soft text-accent",
        success: "border-[#cfe8d7] bg-success-soft text-success",
        warning: "border-[#f2dfbd] bg-warning-soft text-warning",
        danger: "border-[#f2d0c5] bg-danger-soft text-danger",
        outline: "border-line-strong bg-white text-ink-muted",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  },
);

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
