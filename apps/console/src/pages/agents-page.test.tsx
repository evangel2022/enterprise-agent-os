import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import type { AgentListData } from "@eaos/api-client";

import { AgentsPage } from "../pages/agents-page";
import { AgentDetailPage } from "../pages/agent-detail-page";
import { fixtureAgentList } from "../test/fixtures";
import { renderWithProviders, TEST_TENANT_ID } from "../test/render";
import { queryKeys } from "../lib/queries";
import { createTestQueryClient } from "../test/render";

function infinitePages(page: AgentListData) {
  return { pages: [page], pageParams: [null] };
}

function prepareAgents(
  queryClient: ReturnType<typeof createTestQueryClient>,
  page = fixtureAgentList,
) {
  queryClient.setQueryData(queryKeys.agentsForTenant(TEST_TENANT_ID), infinitePages(page));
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

    expect(await screen.findByText("1 of 2 loaded records")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Invoice Reconciliation" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Customer Support Triage" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Clear" }));
    expect(await screen.findByText("2 of 2 loaded records")).toBeInTheDocument();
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
    queryClient.setQueryData(
      queryKeys.agentForTenant(TEST_TENANT_ID, "customer-support-triage"),
      fixtureAgentList.items[0]!,
    );

    renderWithProviders(
      <Routes>
        <Route path="/agents/:agentId" element={<AgentDetailPage />} />
      </Routes>,
      { route: "/agents/customer-support-triage", queryClient },
    );

    await screen.findByRole("heading", { name: "Customer Support Triage" });
    await user.click(screen.getByRole("button", { name: "Execute" }));
    await user.clear(screen.getByLabelText("Message"));
    await user.click(screen.getByRole("button", { name: "Run execution" }));

    expect(screen.getByText("Enter a message before executing.")).toBeInTheDocument();
  });
});
