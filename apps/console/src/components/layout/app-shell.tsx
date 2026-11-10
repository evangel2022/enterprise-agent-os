import { Suspense, useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import { LoadingState, cn } from "@eaos/ui";

import { useUiStore } from "../../stores/ui-store";
import { DesktopSidebar, MobileSidebar } from "./sidebar";
import { Topbar } from "./topbar";
import { pageTitles } from "./navigation";

export function AppShell() {
  const location = useLocation();
  const collapsed = useUiStore((state) => state.sidebarCollapsed);
  const reduceMotion = useUiStore((state) => state.reduceMotion);
  const toggleSidebar = useUiStore((state) => state.toggleSidebar);
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);

  const currentTitle =
    pageTitles[location.pathname] ??
    (location.pathname.startsWith("/agents/") ? "Agent detail" : "Console");

  useEffect(() => {
    document.documentElement.classList.toggle("reduce-motion", reduceMotion);
  }, [reduceMotion]);

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  }, [location.pathname]);

  return (
    <div className="min-h-dvh bg-canvas text-ink">
      <a
        href="#main-content"
        className="fixed left-4 top-4 z-[100] -translate-y-24 rounded-lg bg-ink px-3 py-2 text-[13px] font-medium text-white transition-transform focus:translate-y-0 focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/30"
      >
        Skip to content
      </a>

      <div role="status" aria-live="polite" aria-atomic="true" className="sr-only">
        {currentTitle}
      </div>

      <DesktopSidebar collapsed={collapsed} />
      <MobileSidebar open={mobileNavigationOpen} onOpenChange={setMobileNavigationOpen} />

      <div
        className={cn(
          "flex min-h-dvh flex-col transition-[padding-left] duration-200",
          collapsed ? "lg:pl-[76px]" : "lg:pl-[252px]",
        )}
      >
        <Topbar
          sidebarCollapsed={collapsed}
          onToggleSidebar={toggleSidebar}
          onOpenNavigation={() => setMobileNavigationOpen(true)}
        />

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1480px] flex-1 px-4 pb-10 pt-6 sm:px-6 lg:px-8 lg:pb-12 lg:pt-8"
        >
          <Suspense fallback={<LoadingState label="Loading page…" />}>
            <Outlet />
          </Suspense>
        </main>

        <footer className="mx-auto flex w-full max-w-[1480px] items-center justify-between gap-4 border-t border-line/70 px-4 py-4 text-[11px] text-ink-subtle sm:px-6 lg:px-8">
          <span>Enterprise Agent OS · Phase 1-A foundation</span>
          <span className="hidden sm:inline">
            OIDC authenticated session · Lifecycle-enabled control surface
          </span>
        </footer>
      </div>
    </div>
  );
}
