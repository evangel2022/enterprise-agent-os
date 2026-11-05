import { QueryClientProvider } from "@tanstack/react-query";
import { lazy } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { TooltipProvider } from "@eaos/ui";

import { AppErrorBoundary } from "./components/app-error-boundary";
import { AppShell } from "./components/layout/app-shell";
import { createQueryClient } from "./lib/query-client";
import { NotFoundPage } from "./pages/not-found-page";

const OverviewPage = lazy(() =>
  import("./pages/overview-page").then((module) => ({ default: module.OverviewPage })),
);
const AgentsPage = lazy(() =>
  import("./pages/agents-page").then((module) => ({ default: module.AgentsPage })),
);
const AgentDetailPage = lazy(() =>
  import("./pages/agent-detail-page").then((module) => ({ default: module.AgentDetailPage })),
);
const ToolsMcpPage = lazy(() =>
  import("./pages/tools-mcp-page").then((module) => ({ default: module.ToolsMcpPage })),
);
const PoliciesPage = lazy(() =>
  import("./pages/policies-page").then((module) => ({ default: module.PoliciesPage })),
);
const RunsTracesPage = lazy(() =>
  import("./pages/runs-traces-page").then((module) => ({ default: module.RunsTracesPage })),
);
const ApprovalsPage = lazy(() =>
  import("./pages/approvals-page").then((module) => ({ default: module.ApprovalsPage })),
);
const AuditPage = lazy(() =>
  import("./pages/audit-page").then((module) => ({ default: module.AuditPage })),
);
const SettingsPage = lazy(() =>
  import("./pages/settings-page").then((module) => ({ default: module.SettingsPage })),
);

const queryClient = createQueryClient();

export function App() {
  return (
    <AppErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider delayDuration={220} skipDelayDuration={120}>
          <BrowserRouter>
            <Routes>
              <Route element={<AppShell />}>
                <Route index element={<OverviewPage />} />
                <Route path="agents" element={<AgentsPage />} />
                <Route path="agents/:agentId" element={<AgentDetailPage />} />
                <Route path="tools" element={<ToolsMcpPage />} />
                <Route path="policies" element={<PoliciesPage />} />
                <Route path="runs" element={<RunsTracesPage />} />
                <Route path="approvals" element={<ApprovalsPage />} />
                <Route path="audit" element={<AuditPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="*" element={<NotFoundPage />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </TooltipProvider>
      </QueryClientProvider>
    </AppErrorBoundary>
  );
}
