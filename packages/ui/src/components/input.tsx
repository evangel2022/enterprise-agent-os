import type { InputHTMLAttributes } from "react";

import { cn } from "../lib/utils";

export function Input({
  className,
  type = "text",
  ...props
}: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      type={type}
      className={cn(
        "h-9 w-full rounded-[10px] border border-line-strong bg-white px-3 text-sm text-ink",
        "placeholder:text-ink-subtle",
        "transition-[border-color,box-shadow] duration-150",
        "focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15",
        "disabled:cursor-not-allowed disabled:bg-[#f7f7f8] disabled:opacity-70",
        "aria-[invalid=true]:border-danger aria-[invalid=true]:focus-visible:ring-danger/15",
        className,
      )}
      {...props}
    />
  );
}
