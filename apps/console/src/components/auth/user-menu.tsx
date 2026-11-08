import { LogOut } from "lucide-react";

import { Button, Tooltip, TooltipContent, TooltipTrigger } from "@eaos/ui";

interface UserMenuProps {
  name: string;
  detail?: string;
  onSignOut: () => void;
}

export function UserMenu({ name, detail, onSignOut }: UserMenuProps) {
  const initial = name.trim().charAt(0).toUpperCase() || "?";

  return (
    <div className="flex items-center gap-2">
      <span
        className="flex size-8 shrink-0 items-center justify-center rounded-full bg-accent-soft text-[12px] font-semibold text-accent"
        aria-hidden="true"
      >
        {initial}
      </span>
      <span className="hidden min-w-0 flex-col leading-tight sm:flex">
        <span className="max-w-[180px] truncate text-[12px] font-medium text-ink">{name}</span>
        {detail ? (
          <span className="max-w-[180px] truncate text-[10px] text-ink-subtle">{detail}</span>
        ) : null}
      </span>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button variant="ghost" size="icon" onClick={onSignOut} aria-label={`Sign out ${name}`}>
            <LogOut aria-hidden="true" />
          </Button>
        </TooltipTrigger>
        <TooltipContent side="bottom">Sign out</TooltipContent>
      </Tooltip>
    </div>
  );
}
