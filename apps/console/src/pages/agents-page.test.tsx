import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AgentsPage } from "../pages/agents-page";
import { AgentDetailPage } from "../pages/agent-detail-page";
import { fixtureAgentList } from "../test/fixtures";
import { renderWithProviders } from "../test/render";
import { queryKeys } from "../lib/queries";
import { createTestQueryClient } from "../test/render";

describe("Agents page", () => {
  it("renders the seed inventory and filters it through URL state", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    queryClient.setQueryData(queryKeys.agents, fixtureAgentList);

    renderWithProviders(<AgentsPage />, { route: "/agents", queryClient });

    expect(screen.getByRole("heading", { name: "Agents" })).toBeInTheDocument();
    expect(screen.getByText("2 of 2 records")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Customer Support Triage" })).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Reference state"), "pilot");
    await user.click(screen.getByRole("button", { name: "Apply" }));

    expect(await screen.findByText("1 of 2 records")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Invoice Reconciliation" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Customer Support Triage" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Clear" }));
    expect(await screen.findByText("2 of 2 records")).toBeInTheDocument();
  });

  it("shows the seed source notice and read-only boundary", () => {
    const queryClient = createTestQueryClient();
    queryClient.setQueryData(queryKeys.agents, fixtureAgentList);

    renderWithProviders(<AgentsPage />, { route: "/agents", queryClient });

    expect(screen.getByText("Read-only Phase 1-A inventory")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Register agent/ })).toBeDisabled();
  });
});

describe("Agent detail page", () => {
  it("loads a seed agent and exposes declared tools without fake actions", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    queryClient.setQueryData(queryKeys.agent("customer-support-triage"), {
      agent: fixtureAgentList.items[0]!,
      source: "seed",
      notice: fixtureAgentList.notice,
    });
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
    expect(screen.getByRole("button", { name: /Run agent/ })).toBeDisabled();

    await user.click(screen.getByRole("tab", { name: /Declared tools/ }));
    const toolsSection = screen
      .getByRole("heading", { name: "Declared tool contracts" })
      .closest("section");
    expect(toolsSection).not.toBeNull();
    expect(within(toolsSection as HTMLElement).getByText("help-center.search")).toBeInTheDocument();
    expect(within(toolsSection as HTMLElement).getByText("tickets.escalate")).toBeInTheDocument();
    expect(screen.getByText("Not connected")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Copy record ID" }));
    expect(await screen.findByRole("button", { name: "Copied" })).toBeInTheDocument();
  });
});
