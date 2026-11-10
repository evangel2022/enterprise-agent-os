import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import type { AgentListData, TenantMembershipSummary } from "@eaos/api-client";
import { TooltipProvider } from "@eaos/ui";

import { AgentsPage } from "../pages/agents-page";
import { AgentDetailPage } from "../pages/agent-detail-page";
import { NewAgentPage } from "../pages/new-agent-page";
import { fixtureAgentList } from "../test/fixtures";
import {
  renderWithProviders,
  TEST_TENANT,
  TEST_TENANT_ID,
} from "../test/render";
import { queryKeys } from "../lib/queries";
import { createTestQueryClient } from "../test/render";
import { TenantContextProvider } from "../tenants/tenant-context";

function infinitePages(page: AgentListData) {
  return { pages: [page], pageParams: [null] };
}

function prepareAgents(
  queryClient: ReturnType<typeof createTestQueryClient>,
  page = fixtureAgentList,
) {
  queryClient.setQueryData(queryKeys.agentsForTenant(TEST_TENANT_ID), infinitePages(page));
  queryClient.setQueryData(
    [...queryKeys.agentsForTenant(TEST_TENANT_ID), "draft", "all", "all"],
    infinitePages({
      items: page.items.filter((agent) => agent.status === "draft"),
      next_cursor: null,
      has_more: false,
    }),
  );
}

describe("Agents page", () => {
  it("renders the current API inventory and filters it through URL state", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    prepareAgents(queryClient);

    renderWithProviders(<AgentsPage />, { route: "/agents", queryClient });

    expect(screen.getByRole("heading", { name: "Agents" })).toBeInTheDocument();
    expect(screen.getByText("2 of 2 loaded records")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Customer Support Triage" })).toBeInTheDocument();
    expect(screen.getByText("End of list")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("State"), "draft");
    await user.click(screen.getByRole("button", { name: "Apply" }));

    expect(await screen.findByText("1 of 1 loaded records")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Invoice Reconciliation" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Customer Support Triage" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Clear" }));
    expect(await screen.findByText("2 of 2 loaded records")).toBeInTheDocument();
  });

  it("uses the server Agent-type filter key without client-side state filtering", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    prepareAgents(queryClient);
    queryClient.setQueryData(
      [...queryKeys.agentsForTenant(TEST_TENANT_ID), "all", "all", "workflow"],
      infinitePages({
        items: fixtureAgentList.items.filter((agent) => agent.agent_type === "workflow"),
        next_cursor: null,
        has_more: false,
      }),
    );

    renderWithProviders(<AgentsPage />, { route: "/agents", queryClient });
    await user.selectOptions(screen.getByLabelText("Agent type"), "workflow");
    await user.click(screen.getByRole("button", { name: "Apply" }));

    expect(await screen.findByText("1 of 1 loaded records")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Invoice Reconciliation" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Customer Support Triage" })).not.toBeInTheDocument();
  });

  it("renders a clear empty state when the tenant has no Agents", () => {
    const queryClient = createTestQueryClient();
    prepareAgents(queryClient, { items: [], next_cursor: null, has_more: false });

    renderWithProviders(<AgentsPage />, { route: "/agents", queryClient });

    expect(screen.getByText("No Agents in this tenant")).toBeInTheDocument();
    expect(screen.getAllByText("No records to paginate").length).toBeGreaterThan(0);
  });

  it("shows the next-page state without fabricating a total", () => {
    const queryClient = createTestQueryClient();
    prepareAgents(queryClient, {
      items: fixtureAgentList.items,
      next_cursor: "next-page-cursor",
      has_more: true,
    });

    renderWithProviders(<AgentsPage />, { route: "/agents", queryClient });

    expect(screen.getByText("More records are available.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Load more" })).toBeInTheDocument();
    expect(screen.queryByText(/total/i)).not.toBeInTheDocument();
  });
});

describe("Agent detail page", () => {
  it("renders lifecycle evidence fields and only exposes the Lifecycle Evidence tab to audit readers", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    const agent = fixtureAgentList.items[0]!;
    queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, agent.id), agent);
    queryClient.setQueryData(queryKeys.agentRuns(TEST_TENANT_ID, agent.id), {
      items: [],
      next_cursor: null,
      has_more: false,
    });
    queryClient.setQueryData(queryKeys.agentEvents(TEST_TENANT_ID, agent.id), {
      items: [
        {
          id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
          agent_id: agent.id,
          actor_user_id: "33333333-3333-4333-8333-333333333333",
          action: "activated",
          from_status: "draft",
          to_status: "active",
          reason: null,
          revision: 2,
          request_id: "request-activation",
          occurred_at: "2026-11-08T12:00:00Z",
          metadata: {},
        },
      ],
      next_cursor: null,
      has_more: false,
    });

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      { route: `/agents/${agent.id}`, queryClient },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    expect(screen.queryByText(/not implemented/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/read-only/i)).not.toBeInTheDocument();
    expect(screen.getByText("Runtime execution")).toBeInTheDocument();
    expect(screen.getByText("Compliance audit")).toBeInTheDocument();
    expect(screen.getByText("Created by")).toBeInTheDocument();
    expect(screen.getByText("Updated by")).toBeInTheDocument();
    expect(screen.queryByText("Archived by")).not.toBeInTheDocument();
    expect(screen.getAllByText("33333333-3333-4333-8333-333333333333").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("tab", { name: /Lifecycle Evidence/ }));
    expect(screen.getByRole("heading", { name: "Lifecycle Evidence" })).toBeInTheDocument();
    expect(screen.getByText("Actor User ID")).toBeInTheDocument();
    expect(screen.getByText("request-activation")).toBeInTheDocument();
    expect(screen.getByText("activated")).toBeInTheDocument();
  });

  it("shows archived actor only for an archived Agent", async () => {
    const queryClient = createTestQueryClient();
    const archived = {
      ...fixtureAgentList.items[0]!,
      status: "archived" as const,
      archived_at: "2026-11-08T13:00:00Z",
      archived_by: "44444444-4444-4444-8444-444444444444",
    };
    queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, archived.id), archived);
    queryClient.setQueryData(queryKeys.agentRuns(TEST_TENANT_ID, archived.id), {
      items: [],
      next_cursor: null,
      has_more: false,
    });
    queryClient.setQueryData(queryKeys.agentEvents(TEST_TENANT_ID, archived.id), {
      items: [],
      next_cursor: null,
      has_more: false,
    });

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      { route: `/agents/${archived.id}`, queryClient },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    expect(screen.getByText("Archived by")).toBeInTheDocument();
    expect(screen.getByText("44444444-4444-4444-8444-444444444444")).toBeInTheDocument();
  });

  it("does not show lifecycle or execution actions to a viewer", async () => {
    const queryClient = createTestQueryClient();
    const agent = fixtureAgentList.items[0]!;
    queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, agent.id), agent);
    queryClient.setQueryData(queryKeys.agentRuns(TEST_TENANT_ID, agent.id), {
      items: [],
      next_cursor: null,
      has_more: false,
    });

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      {
        route: `/agents/${agent.id}`,
        queryClient,
        tenant: { ...TEST_TENANT, role: "viewer" },
      },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    expect(screen.getByText(/Read-only access/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Execute" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Disable" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Archive" })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: /Lifecycle Evidence/ })).not.toBeInTheDocument();
  });

  it("shows operator edit and execute but not lifecycle or evidence controls", async () => {
    const queryClient = createTestQueryClient();
    const agent = fixtureAgentList.items[0]!;
    queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, agent.id), agent);
    queryClient.setQueryData(queryKeys.agentRuns(TEST_TENANT_ID, agent.id), {
      items: [],
      next_cursor: null,
      has_more: false,
    });

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      {
        route: `/agents/${agent.id}`,
        queryClient,
        tenant: { ...TEST_TENANT, role: "operator" },
      },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Execute" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Disable" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Archive" })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: /Lifecycle Evidence/ })).not.toBeInTheDocument();
  });

  it("blocks direct New Agent access for a viewer", () => {
    renderWithProviders(<NewAgentPage />, {
      route: "/agents/new",
      tenant: { ...TEST_TENANT, role: "viewer" },
    });

    expect(
      screen.getByRole("heading", { name: "Create Agent unavailable" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/agent:create permission/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Config JSON")).not.toBeInTheDocument();
  });

  it("uses the tenant in the Agent inventory query key", () => {
    const tenantA = { ...TEST_TENANT };
    const tenantB: TenantMembershipSummary = {
      ...TEST_TENANT,
      tenant_id: "55555555-5555-4555-8555-555555555555",
      tenant_slug: "tenant-b",
      tenant_name: "Tenant B",
    };
    const queryClient = createTestQueryClient();
    queryClient.setQueryData(
      queryKeys.agentsForTenant(tenantA.tenant_id),
      infinitePages(fixtureAgentList),
    );
    queryClient.setQueryData(
      queryKeys.agentsForTenant(tenantB.tenant_id),
      infinitePages({
        items: [
          {
            ...fixtureAgentList.items[1]!,
            id: "66666666-6666-4666-8666-666666666666",
            name: "Tenant B Agent",
          },
        ],
        next_cursor: null,
        has_more: false,
      }),
    );

    function Harness({ tenant }: { tenant: TenantMembershipSummary }) {
      return (
        <QueryClientProvider client={queryClient}>
          <TenantContextProvider
            value={{ tenant, tenants: [tenant], selectTenant: () => undefined }}
          >
            <TooltipProvider>
              <MemoryRouter initialEntries={["/agents"]}>
                <AgentsPage />
              </MemoryRouter>
            </TooltipProvider>
          </TenantContextProvider>
        </QueryClientProvider>
      );
    }

    const view = render(<Harness tenant={tenantA} />);
    expect(screen.getByRole("link", { name: "Customer Support Triage" })).toBeInTheDocument();

    view.rerender(<Harness tenant={tenantB} />);
    expect(screen.getByRole("link", { name: "Tenant B Agent" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Customer Support Triage" })).not.toBeInTheDocument();
  });

  it("hides New agent from a viewer", () => {
    const queryClient = createTestQueryClient();
    prepareAgents(queryClient);

    renderWithProviders(<AgentsPage />, {
      route: "/agents",
      queryClient,
      tenant: { ...TEST_TENANT, role: "viewer" },
    });

    expect(screen.getByRole("heading", { name: "Agents" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /New agent/ })).not.toBeInTheDocument();
  });

  it("renders the current API Agent record and active execution control", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    queryClient.setQueryData(
      queryKeys.agentForTenant(TEST_TENANT_ID, "customer-support-triage"),
      fixtureAgentList.items[0]!,
    );
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      { route: "/agents/customer-support-triage", queryClient },
    );

    expect(
      await screen.findByRole("heading", { name: "Customer Support Triage" }),
    ).toBeInTheDocument();
    expect(
      screen.getAllByText(
        "Classifies inbound support requests and drafts a routing recommendation.",
      ).length,
    ).toBeGreaterThan(0);
    expect(screen.getByText("Revision 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Execute" })).toBeEnabled();

    const recordSection = screen
      .getByRole("heading", { name: "Record summary" })
      .closest("section");
    expect(recordSection).not.toBeNull();
    expect(
      within(recordSection as HTMLElement).getByText("customer-support-triage"),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Copy record ID" }));
    expect(await screen.findByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("does not enable Execute for a non-active Agent", async () => {
    const queryClient = createTestQueryClient();
    const draft = {
      ...fixtureAgentList.items[0]!,
      id: "77777777-7777-4777-8777-777777777777",
      status: "draft" as const,
      revision: 1,
    };
    queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, draft.id), draft);

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      { route: `/agents/${draft.id}`, queryClient },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    expect(
      screen.getByRole("button", { name: "Execute agent — Agent is not active" }),
    ).toBeDisabled();
  });

  it("renders persisted execution history and selects a run", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    const agent = fixtureAgentList.items[0]!;
    queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, agent.id), agent);
    queryClient.setQueryData(queryKeys.agentRuns(TEST_TENANT_ID, agent.id), {
      items: [
        {
          id: "88888888-8888-4888-8888-888888888888",
          tenant_id: TEST_TENANT_ID,
          agent_id: agent.id,
          agent_revision: 3,
          actor_user_id: "33333333-3333-4333-8333-333333333333",
          request_id: "request-history",
          trace_id: "99999999-9999-4999-8999-999999999999",
          status: "succeeded",
          input: { message: "Hello EAOS" },
          output: { runtime: "deterministic-echo", message: "Hello EAOS" },
          error: null,
          created_at: "2026-11-08T12:00:00Z",
          started_at: "2026-11-08T12:00:00.1Z",
          completed_at: "2026-11-08T12:00:00.2Z",
        },
      ],
      next_cursor: null,
      has_more: false,
    });

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      { route: `/agents/${agent.id}`, queryClient },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    await user.click(screen.getByRole("tab", { name: /Runs/ }));
    expect(await screen.findByRole("heading", { name: "Execution history" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /88888888-8888-4888-8888-888888888888/ }));
    expect(screen.getByText("Run result")).toBeInTheDocument();
    expect(screen.getByText(/deterministic-echo/)).toBeInTheDocument();
  });

  it("rejects an empty natural-language message before execution", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    const agent = fixtureAgentList.items[0]!;
    queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, agent.id), agent);
    queryClient.setQueryData(queryKeys.agentRuns(TEST_TENANT_ID, agent.id), {
      items: [],
      next_cursor: null,
      has_more: false,
    });
    queryClient.setQueryData(queryKeys.unknownOutcomeCheck(TEST_TENANT_ID, agent.id), {
      pages: [{ items: [], next_cursor: null, has_more: false }],
      pageParams: [null],
    });

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      { route: `/agents/${agent.id}`, queryClient },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    await user.click(screen.getByRole("button", { name: "Execute" }));
    await user.clear(screen.getByLabelText("Message"));
    await user.click(screen.getByRole("button", { name: "Run execution" }));

    expect(screen.getByText("Enter a message before executing.")).toBeInTheDocument();
  });
});
