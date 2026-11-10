import { QueryClientProvider } from "@tanstack/react-query";
import { lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { TooltipProvider } from "@eaos/ui";

import { AuthGate } from "./auth/auth-gate";
import { AppErrorBoundary } from "./components/app-error-boundary";
import { AppShell } from "./components/layout/app-shell";
import { createQueryClient } from "./lib/query-client";
import { NotFoundPage } from "./pages/not-found-page";
import { TenantProvider } from "./tenants/tenant-context";

const OverviewPage = lazy(() =>
  import("./pages/overview-page").then((module) => ({ default: module.OverviewPage })),
);
const AgentsPage = lazy(() =>
  import("./pages/agents-page").then((module) => ({ default: module.AgentsPage })),
);
const AgentDetailPage = lazy(() =>
  import("./pages/agent-detail-page").then((module) => ({ default: module.AgentDetailPage })),
);
const NewAgentPage = lazy(() =>
  import("./pages/new-agent-page").then((module) => ({ default: module.NewAgentPage })),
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
const RunDetailPage = lazy(() =>
  import("./pages/run-detail-page").then((module) => ({ default: module.RunDetailPage })),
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
      <AuthGate queryClient={queryClient}>
        <QueryClientProvider client={queryClient}>
          <TenantProvider>
            <TooltipProvider delayDuration={220} skipDelayDuration={120}>
              <BrowserRouter>
                <Routes>
                  <Route element={<AppShell />}>
                    <Route index element={<OverviewPage />} />
                    <Route path="auth/callback" element={<Navigate to="/" replace />} />
                    <Route path="agents" element={<AgentsPage />} />
                    <Route path="agents/new" element={<NewAgentPage />} />
                    <Route path="agents/:agentId" element={<AgentDetailPage />} />
                    <Route path="tools" element={<ToolsMcpPage />} />
                    <Route path="policies" element={<PoliciesPage />} />
                    <Route path="runs" element={<RunsTracesPage />} />
                    <Route path="runs/:runId" element={<RunDetailPage />} />
                    <Route path="approvals" element={<ApprovalsPage />} />
                    <Route path="audit" element={<AuditPage />} />
                    <Route path="settings" element={<SettingsPage />} />
                    <Route path="*" element={<NotFoundPage />} />
                  </Route>
                </Routes>
              </BrowserRouter>
            </TooltipProvider>
          </TenantProvider>
        </QueryClientProvider>
      </AuthGate>
    </AppErrorBoundary>
  );
}
