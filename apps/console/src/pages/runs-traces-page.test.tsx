import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";

import type { ExecutionRun } from "@eaos/api-client";

import { RunDetailPage } from "../pages/run-detail-page";
import { RunsTracesPage } from "../pages/runs-traces-page";
import { queryKeys } from "../lib/queries";
import { fixtureAgentList } from "../test/fixtures";
import {
  renderWithProviders,
  TEST_TENANT_ID,
  createTestQueryClient,
} from "../test/render";

function runFixture(
  id: string,
  overrides: Partial<ExecutionRun> & Pick<ExecutionRun, "status">,
): ExecutionRun {
  const agent = fixtureAgentList.items[0]!;
  return {
    id,
    tenant_id: TEST_TENANT_ID,
    agent_id: agent.id,
    agent_revision: 3,
    actor_user_id: "33333333-3333-4333-8333-333333333333",
    request_id: `request-${id}`,
    trace_id: "66666666-6666-4666-8666-666666666666",
    input: { message: "Hello EAOS" },
    output: overrides.status === "succeeded" ? { runtime: "deterministic-echo" } : null,
    error: null,
    provider: "deepseek",
    model: "deepseek-flash",
    provider_request_id: "provider-request-1",
    prompt_tokens: 10,
    completion_tokens: 4,
    total_tokens: 14,
    latency_ms: 123,
    created_at: "2026-11-08T12:00:00Z",
    started_at: "2026-11-08T12:00:00.1Z",
    completed_at: overrides.status === "running" ? null : "2026-11-08T12:00:00.2Z",
    ...overrides,
  };
}

function seedAgents(queryClient: ReturnType<typeof createTestQueryClient>) {
  queryClient.setQueryData(queryKeys.agentsForTenant(TEST_TENANT_ID), {
    pages: [fixtureAgentList],
    pageParams: [null],
  });
}

function seedRuns(
  queryClient: ReturnType<typeof createTestQueryClient>,
  filters: { agentId?: string; status?: "failed" | "succeeded"; cursor?: string | null },
  data: { items: ExecutionRun[]; next_cursor?: string | null; has_more?: boolean },
) {
  queryClient.setQueryData(queryKeys.runsForTenant(TEST_TENANT_ID, filters), {
    items: data.items,
    next_cursor: data.next_cursor ?? null,
    has_more: data.has_more ?? false,
  });
}

function renderRuns() {
  return (
    <Routes>
      <Route path="/runs" element={<RunsTracesPage />} />
      <Route path="/runs/:runId" element={<RunDetailPage />} />
    </Routes>
  );
}

describe("global Runs workbench", () => {
  it("lists global Runs and opens a direct-link detail with unknown outcome warning", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    seedAgents(queryClient);
    const run = runFixture("88888888-8888-4888-8888-888888888888", {
      status: "failed",
      error: {
        code: "execution_interrupted_outcome_unknown",
        message: "Outcome unknown.",
      },
    });
    seedRuns(queryClient, {}, { items: [run] });
    queryClient.setQueryData(queryKeys.runForTenant(TEST_TENANT_ID, run.id), run);

    renderWithProviders(renderRuns(), { route: "/runs", queryClient });

    expect(await screen.findByRole("heading", { name: "Runs & Traces" })).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Tenant execution runs" });
    expect(within(table).getByText("Customer Support Triage")).toBeInTheDocument();
    expect(within(table).getByText("Outcome unknown")).toBeInTheDocument();
    expect(within(table).getByText("execution_interrupted_outcome_unknown")).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: `Open run ${run.id.slice(0, 8)}` }));
    expect(await screen.findByRole("heading", { name: "Run detail" })).toBeInTheDocument();
    expect(screen.getByTestId("run-outcome-unknown")).toBeInTheDocument();
    expect(screen.getByText("执行结果未知")).toBeInTheDocument();
  });

  it("resets cursor when status changes and uses the new filtered query", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    seedAgents(queryClient);
    const success = runFixture("11111111-1111-4111-8111-111111111111", {
      status: "succeeded",
    });
    const failed = runFixture("22222222-2222-4222-8222-222222222222", {
      status: "failed",
      error: { code: "fixture_failure", message: "Failure" },
    });
    seedRuns(queryClient, {}, { items: [success] });
    seedRuns(queryClient, { status: "failed" }, { items: [failed] });

    renderWithProviders(renderRuns(), { route: "/runs", queryClient });

    const table = await screen.findByRole("table", { name: "Tenant execution runs" });
    expect(within(table).getByText("Succeeded")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Filter runs by status"), "failed");
    const filteredTable = await screen.findByRole("table", { name: "Tenant execution runs" });
    expect(within(filteredTable).getByText("Failed")).toBeInTheDocument();
    expect(within(filteredTable).queryByText("Succeeded")).not.toBeInTheDocument();
  });

  it("filters the global list by Agent", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    seedAgents(queryClient);
    const invoiceAgent = fixtureAgentList.items[1]!;
    const invoiceRun = runFixture("33333333-3333-4333-8333-333333333333", {
      status: "succeeded",
      agent_id: invoiceAgent.id,
    });
    seedRuns(queryClient, {}, { items: [] });
    seedRuns(queryClient, { agentId: invoiceAgent.id }, { items: [invoiceRun] });

    renderWithProviders(renderRuns(), { route: "/runs", queryClient });

    await screen.findByRole("table", { name: "Tenant execution runs" });
    await user.selectOptions(screen.getByLabelText("Filter runs by Agent"), invoiceAgent.id);
    const table = await screen.findByRole("table", { name: "Tenant execution runs" });
    expect(within(table).getByText(invoiceRun.id)).toBeInTheDocument();
    expect(within(table).getByText("Invoice Reconciliation")).toBeInTheDocument();
  });

  it("loads a direct /runs/:runId URL without list state", async () => {
    const queryClient = createTestQueryClient();
    const run = runFixture("44444444-4444-4444-8444-444444444444", {
      status: "failed",
      error: {
        code: "execution_interrupted_before_dispatch",
        message: "Interrupted before dispatch.",
      },
    });
    queryClient.setQueryData(queryKeys.runForTenant(TEST_TENANT_ID, run.id), run);

    renderWithProviders(renderRuns(), { route: `/runs/${run.id}`, queryClient });

    expect(await screen.findByRole("heading", { name: "Run detail" })).toBeInTheDocument();
    expect(screen.getByText("执行已中断，确认尚未派发给 Provider。")).toBeInTheDocument();
    expect(screen.getByText(run.id)).toBeInTheDocument();
  });

  it("supports next and previous cursor pages without mixing cursors", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    seedAgents(queryClient);
    const first = runFixture("11111111-1111-4111-8111-111111111111", {
      status: "succeeded",
    });
    const second = runFixture("22222222-2222-4222-8222-222222222222", {
      status: "succeeded",
    });
    seedRuns(queryClient, {}, { items: [first], next_cursor: "cursor-2", has_more: true });
    seedRuns(queryClient, { cursor: "cursor-2" }, { items: [second] });

    renderWithProviders(renderRuns(), { route: "/runs", queryClient });

    expect(await screen.findByText(first.id)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText(second.id)).toBeInTheDocument();
    expect(screen.queryByText(first.id)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByText(first.id)).toBeInTheDocument();
    expect(screen.queryByText(second.id)).not.toBeInTheDocument();
  });

  it("shows an empty state for a filtered result", async () => {
    const queryClient = createTestQueryClient();
    seedAgents(queryClient);
    seedRuns(queryClient, {}, { items: [] });
    renderWithProviders(renderRuns(), { route: "/runs", queryClient });

    expect(await screen.findByText("No Runs match these filters")).toBeInTheDocument();
  });

  it("shows an error state when the runs query fails", async () => {
    const queryClient = createTestQueryClient();
    seedAgents(queryClient);
    renderWithProviders(renderRuns(), { route: "/runs", queryClient });

    await waitFor(() => {
      expect(screen.getByText("Runs could not be loaded")).toBeInTheDocument();
    });
  });
});
