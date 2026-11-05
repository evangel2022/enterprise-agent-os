import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ButtonHTMLAttributes } from "react";

import { cn } from "../lib/utils";

export const buttonVariants = cva(
  [
    "inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-[10px]",
    "text-sm font-medium leading-none transition-colors duration-150",
    "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20",
    "disabled:pointer-events-none disabled:opacity-45",
    "[&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  ].join(" "),
  {
    variants: {
      variant: {
        primary:
          "border border-accent bg-accent text-white shadow-[0_1px_2px_rgba(0,0,0,0.12)] hover:border-accent-hover hover:bg-accent-hover active:translate-y-px",
        secondary:
          "border border-line-strong bg-white text-ink shadow-[0_1px_1px_rgba(0,0,0,0.03)] hover:border-[#c2c2c7] hover:bg-[#fafafa] active:translate-y-px",
        ghost: "border border-transparent text-ink-soft hover:bg-black/[0.045] hover:text-ink",
        danger:
          "border border-danger bg-danger text-white hover:bg-[#a92c00] active:translate-y-px",
        quiet: "border border-transparent text-accent hover:bg-accent-soft hover:text-accent",
      },
      size: {
        sm: "h-8 px-3 text-[13px]",
        default: "h-9 px-3.5",
        lg: "h-10 px-4",
        icon: "size-9",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

export function Button({ className, variant, size, asChild = false, type, ...props }: ButtonProps) {
  const Component = asChild ? Slot : "button";
  return (
    <Component
      type={asChild ? undefined : (type ?? "button")}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}
