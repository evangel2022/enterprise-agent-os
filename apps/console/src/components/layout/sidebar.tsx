import { X } from "lucide-react";
import { NavLink } from "react-router-dom";

import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle, cn } from "@eaos/ui";

import { BrandMark } from "./brand-mark";
import { navigation, type NavItem } from "./navigation";

interface SidebarProps {
  collapsed?: boolean | undefined;
  onNavigate?: (() => void) | undefined;
}

function NavRow({
  item,
  collapsed = false,
  onNavigate = () => undefined,
}: {
  item: NavItem;
  collapsed?: boolean;
  onNavigate?: (() => void) | undefined;
}) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      end={item.end ?? false}
      onClick={onNavigate}
      title={item.label}
      aria-label={item.label}
      className={({ isActive }) =>
        cn(
          "group relative flex h-9 items-center gap-2.5 rounded-[9px] px-2.5 text-[13px] font-medium",
          "transition-colors duration-150",
          "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20",
          isActive
            ? "bg-[#e9f3ff] text-accent"
            : "text-ink-muted hover:bg-black/[0.038] hover:text-ink",
          collapsed && "justify-center px-0",
        )
      }
    >
      <Icon className="size-[16px] shrink-0" strokeWidth={1.8} aria-hidden="true" />
      <span className={cn("min-w-0 flex-1 truncate", collapsed && "sr-only")}>{item.label}</span>
      {!collapsed && item.availability === "planned" ? (
        <span className="rounded-full bg-black/[0.035] px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.05em] text-ink-subtle">
          Soon
        </span>
      ) : null}
      {!collapsed && item.availability === "preview" ? (
        <span className="rounded-full bg-accent-soft px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.05em] text-accent">
          Preview
        </span>
      ) : null}
    </NavLink>
  );
}

function SidebarBody({ collapsed = false, onNavigate }: SidebarProps) {
  return (
    <div className="flex h-full flex-col">
      <div className={cn("flex h-16 items-center px-4", collapsed && "justify-center px-0")}>
        <NavLink
          to="/"
          onClick={onNavigate}
          className="flex min-w-0 items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
          aria-label="Enterprise Agent OS home"
        >
          <BrandMark />
          <span className={cn("min-w-0", collapsed && "hidden")}>
            <span className="block truncate text-[13px] font-semibold tracking-[-0.015em] text-ink">
              Enterprise Agent OS
            </span>
            <span className="mt-0.5 block text-[10px] font-medium uppercase tracking-[0.08em] text-ink-subtle">
              Governance console
            </span>
          </span>
        </NavLink>
      </div>

      <nav
        aria-label="Primary navigation"
        className="scrollbar-subtle flex-1 overflow-y-auto px-3 pb-4 pt-2"
      >
        {navigation.map((group) => (
          <div key={group.label} className="mb-5 last:mb-0">
            <p
              className={cn(
                "mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.09em] text-ink-subtle",
                collapsed && "sr-only",
              )}
            >
              {group.label}
            </p>
            <div className="space-y-0.5">
              {group.items.map((item) => (
                <NavRow key={item.to} item={item} collapsed={collapsed} onNavigate={onNavigate} />
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className={cn("border-t border-line p-3", collapsed && "px-2")}>
        <div
          className={cn(
            "rounded-[11px] border border-line bg-white p-3",
            collapsed && "flex justify-center border-0 bg-transparent p-0",
          )}
        >
          <div className="flex items-center gap-2">
            <span className="relative flex size-2 shrink-0">
              <span className="absolute inline-flex size-full rounded-full bg-success/30" />
              <span className="relative inline-flex size-2 rounded-full bg-success" />
            </span>
            {!collapsed ? (
              <div>
                <p className="text-[11px] font-semibold text-ink">Phase 1-A</p>
                <p className="mt-0.5 text-[10px] text-ink-subtle">Foundation release</p>
              </div>
            ) : (
              <span className="sr-only">Phase 1-A foundation release</span>
            )}
          </div>
          {!collapsed ? (
            <p className="mt-2 text-[10px] leading-4 text-ink-subtle">
              Read-only inventory. Authentication ships in Phase 1-B.
            </p>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function DesktopSidebar({ collapsed = false }: SidebarProps) {
  return (
    <aside
      className={cn(
        "fixed inset-y-0 left-0 z-40 hidden border-r border-line bg-[#fbfbfc] transition-[width] duration-200 lg:block",
        collapsed ? "w-[76px]" : "w-[252px]",
      )}
      aria-label="Application sidebar"
    >
      <SidebarBody collapsed={collapsed} />
    </aside>
  );
}

interface MobileSidebarProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function MobileSidebar({ open, onOpenChange }: MobileSidebarProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        hideClose
        className="left-0 top-0 h-dvh w-[min(288px,86vw)] max-w-none translate-x-0 rounded-none rounded-r-[16px] border-y-0 border-l-0 p-0"
      >
        <DialogTitle className="sr-only">Primary navigation</DialogTitle>
        <DialogDescription className="sr-only">
          Navigate the Enterprise Agent OS governance console.
        </DialogDescription>
        <div className="absolute right-3 top-3 z-10">
          <DialogClose
            className="flex size-8 items-center justify-center rounded-full text-ink-muted hover:bg-black/[0.05] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
            aria-label="Close navigation"
          >
            <X className="size-4" aria-hidden="true" />
          </DialogClose>
        </div>
        <SidebarBody onNavigate={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}
