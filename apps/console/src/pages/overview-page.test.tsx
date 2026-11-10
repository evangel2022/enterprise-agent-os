import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ExecutionRun } from "@eaos/api-client";
import { TooltipProvider } from "@eaos/ui";

import { AuthSessionProvider } from "../auth/auth-session";
import { OverviewPage } from "./overview-page";
import { createTestQueryClient, TEST_TENANT } from "../test/render";
import { TenantContextProvider } from "../tenants/tenant-context";

const meta = { request_id: "request-overview", timestamp: "2026-11-09T12:00:00Z" };

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function makeRun(
  overrides: Partial<ExecutionRun> & Pick<ExecutionRun, "id" | "status">,
): ExecutionRun {
  return {
    tenant_id: "11111111-1111-4111-8111-111111111111",
    agent_id: "22222222-2222-4222-8222-222222222222",
    agent_revision: 2,
    actor_user_id: "33333333-3333-4333-8333-333333333333",
    request_id: `request-${overrides.id}`,
    trace_id: "44444444-4444-4444-8444-444444444444",
    input: {},
    output: null,
    error: null,
    provider: "echo",
    model: "test",
    provider_request_id: null,
    prompt_tokens: null,
    completion_tokens: null,
    total_tokens: null,
    latency_ms: 100,
    created_at: "2026-11-09T11:00:00Z",
    started_at: "2026-11-09T11:00:01Z",
    completed_at: "2026-11-09T11:00:02Z",
    ...overrides,
  };
}

function summaryFixture({
  window = "7d",
  totalAgents = 12,
  activeAgents = totalAgents === 0 ? 0 : 7,
  totalRuns = 40,
  succeeded = 25,
  failed = 15,
  unknown = 4,
  before = 3,
  queued = 2,
  running = 1,
  successRate = 25 / 40,
  failureRate = 15 / 40,
}: {
  window?: "7d" | "30d";
  totalAgents?: number;
  activeAgents?: number;
  totalRuns?: number;
  succeeded?: number;
  failed?: number;
  unknown?: number;
  before?: number;
  queued?: number;
  running?: number;
  successRate?: number | null;
  failureRate?: number | null;
}) {
  return {
    generated_at: "2026-11-09T12:00:00Z",
    window,
    window_start: window === "7d" ? "2026-11-02T12:00:00Z" : "2026-10-10T12:00:00Z",
    window_end: "2026-11-09T12:00:00Z",
    agents: {
      draft: Math.max(0, totalAgents - activeAgents - (totalAgents === 0 ? 0 : 1)),
      active: activeAgents,
      disabled: totalAgents === 0 ? 0 : 1,
      archived: 0,
      total: totalAgents,
    },
    runs: {
      total: totalRuns,
      queued,
      running,
      succeeded,
      failed,
      unknown_outcome: unknown,
      before_dispatch_interrupted: before,
      other_failed: Math.max(0, failed - unknown - before),
      terminal_total: succeeded + failed,
      success_rate: successRate,
      failure_rate: failureRate,
      rate_denominator: "succeeded + failed",
    },
    trend: [
      {
        date: "2026-11-08",
        total: totalRuns,
        succeeded,
        failed,
        unknown_outcome: unknown,
        before_dispatch_interrupted: before,
      },
      {
        date: "2026-11-09",
        total: 0,
        succeeded: 0,
        failed: 0,
        unknown_outcome: 0,
        before_dispatch_interrupted: 0,
      },
    ],
  };
}

function summaryResponse(input: {
  window?: "7d" | "30d";
  totalAgents?: number;
  totalRuns?: number;
  succeeded?: number;
  failed?: number;
  unknown?: number;
  before?: number;
  successRate?: number | null;
} = {}) {
  return jsonResponse({ data: summaryFixture(input), meta });
}

function runsResponse(items: ExecutionRun[] = []) {
  return jsonResponse({
    data: { items, next_cursor: null, has_more: false },
    meta,
  });
}

function requestUrl(input: RequestInfo | URL): string {
  if (typeof input === "string") {
    return input;
  }
  return input instanceof URL ? input.toString() : input.url;
}

function defaultFetch(
  summary: () => Response = () => summaryResponse(),
  runs: () => Response = () => runsResponse(),
) {
  return vi.fn<typeof fetch>((input) => {
    const url = requestUrl(input);
    if (url.includes("/operations/summary")) {
      return Promise.resolve(summary());
    }
    if (url.includes("/api/v1/runs")) {
      return Promise.resolve(runs());
    }
    return Promise.resolve(runsResponse());
  });
}

function Providers({
  children,
  tenant = TEST_TENANT,
  queryClient = createTestQueryClient(),
}: {
  children: ReactNode;
  tenant?: typeof TEST_TENANT;
  queryClient?: ReturnType<typeof createTestQueryClient>;
}) {
  return (
    <QueryClientProvider client={queryClient}>
      <TenantContextProvider
        value={{
          tenant,
          tenants: [tenant],
          selectTenant: () => undefined,
        }}
      >
        <AuthSessionProvider accessToken="test-token" onUnauthorized={() => undefined}>
          <TooltipProvider>
            <MemoryRouter initialEntries={["/"]}>{children}</MemoryRouter>
          </TooltipProvider>
        </AuthSessionProvider>
      </TenantContextProvider>
    </QueryClientProvider>
  );
}

function metric(label: string): HTMLElement {
  const kpis = screen.getByLabelText("Operations key performance indicators");
  const element = within(kpis).getByText(label).closest("section");
  if (!element) {
    throw new Error(`Metric section not found for ${label}`);
  }
  return element;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Agent Operations Overview", () => {
  it("renders server KPIs, trend and attention from the summary response", async () => {
    const fetchMock = defaultFetch(
      undefined,
      () =>
        runsResponse([
          makeRun({
            id: "88888888-8888-4888-8888-888888888888",
            status: "succeeded",
          }),
          makeRun({
            id: "99999999-9999-4999-8999-999999999999",
            status: "failed",
            error: {
              code: "execution_interrupted_outcome_unknown",
              message: "Outcome unknown.",
            },
          }),
        ]),
    );
    vi.stubGlobal("fetch", fetchMock);

    render(
      <Providers>
        <OverviewPage />
      </Providers>,
    );

    expect(
      await screen.findByRole("heading", { name: "Agent Operations" }),
    ).toBeInTheDocument();
    await screen.findByText("Total Agents");

    expect(within(metric("Total Agents")).getByText("12")).toBeInTheDocument();
    expect(within(metric("Active Agents")).getByText("7")).toBeInTheDocument();
    expect(within(metric("Total Runs")).getByText("40")).toBeInTheDocument();
    expect(within(metric("Success Rate")).getByText("62.5%")).toBeInTheDocument();
    expect(
      within(metric("Success Rate")).getByText(/Succeeded \/ \(Succeeded \+ Failed\)/),
    ).toBeInTheDocument();
    expect(within(metric("Failed Runs")).getByText("15")).toBeInTheDocument();
    expect(within(metric("Unknown Outcome")).getByText("4")).toBeInTheDocument();
    expect(screen.getByText("Before dispatch")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /Execution trends by UTC day/ }),
    ).toBeInTheDocument();
    expect(screen.getByText("99999999")).toBeInTheDocument();
    expect(screen.getByText("Outcome unknown")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/operations/summary?window=7d"),
      expect.anything(),
    );
  });

  it("switches windows with a new server request and displays null rates as unavailable", async () => {
    const fetchMock = vi.fn<typeof fetch>((input) => {
      const url = requestUrl(input);
      if (url.includes("window=30d")) {
        return Promise.resolve(
          summaryResponse({
            window: "30d",
            totalRuns: 0,
            succeeded: 0,
            failed: 0,
            unknown: 0,
            before: 0,
            successRate: null,
          }),
        );
      }
      if (url.includes("/operations/summary")) {
        return Promise.resolve(summaryResponse());
      }
      return Promise.resolve(runsResponse());
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <Providers>
        <OverviewPage />
      </Providers>,
    );
    await screen.findByText("Total Agents");

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Show last 30 days/ }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("window=30d"),
        expect.anything(),
      );
    });
    expect(
      await screen.findByText("No terminal Runs in this window"),
    ).toBeInTheDocument();
    expect(within(metric("Success Rate")).getByText("—")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Show last 30 days/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  it("refreshes through a real request", async () => {
    const fetchMock = defaultFetch();
    vi.stubGlobal("fetch", fetchMock);
    render(
      <Providers>
        <OverviewPage />
      </Providers>,
    );
    await screen.findByText("Total Agents");
    const callsBefore = fetchMock.mock.calls.filter(([url]) =>
      requestUrl(url).includes("/operations/summary"),
    ).length;

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Refresh" }));

    await waitFor(() => {
      const callsAfter = fetchMock.mock.calls.filter(([url]) =>
        requestUrl(url).includes("/operations/summary"),
      ).length;
      expect(callsAfter).toBeGreaterThan(callsBefore);
    });
  });

  it("shows loading, error and retry states without stale KPI content", async () => {
    let resolveSummary: ((value: Response) => void) | undefined;
    const pendingSummary = new Promise<Response>((resolve) => {
      resolveSummary = resolve;
    });
    const fetchMock = vi.fn<typeof fetch>((input) => {
      const url = requestUrl(input);
      if (url.includes("/operations/summary")) {
        return pendingSummary;
      }
      return Promise.resolve(runsResponse());
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <Providers>
        <OverviewPage />
      </Providers>,
    );
    expect(screen.getByLabelText("Loading Agent Operations")).toBeInTheDocument();

    resolveSummary?.(
      jsonResponse(
        {
          error: { code: "internal_error", message: "Summary unavailable.", details: null },
          meta,
        },
        500,
      ),
    );
    expect(
      await screen.findByText("Operations summary is unavailable"),
    ).toBeInTheDocument();
    expect(screen.queryByText("Total Agents")).not.toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(fetchMock.mock.calls.length).toBeGreaterThan(0);
  });

  it("renders a true empty tenant with zero metrics and a navigation action", async () => {
    vi.stubGlobal(
      "fetch",
      defaultFetch(
        () => summaryResponse({ totalAgents: 0, totalRuns: 0, successRate: null }),
        () => runsResponse(),
      ),
    );
    render(
      <Providers>
        <OverviewPage />
      </Providers>,
    );

    await screen.findByText("No operations activity yet");
    expect(within(metric("Total Agents")).getByText("0")).toBeInTheDocument();
    expect(within(metric("Total Runs")).getByText("0")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open Agent Registry/ })).toHaveAttribute(
      "href",
      "/agents",
    );
  });

  it("does not display a previous tenant's KPI while the new tenant is loading", async () => {
    const tenantB = {
      ...TEST_TENANT,
      tenant_id: "55555555-5555-4555-8555-555555555555",
      tenant_slug: "tenant-b",
      tenant_name: "Tenant B",
    };
    let resolveTenantB: ((value: Response) => void) | undefined;
    const tenantBPromise = new Promise<Response>((resolve) => {
      resolveTenantB = resolve;
    });
    const fetchMock = vi.fn<typeof fetch>((input, init) => {
      const url = requestUrl(input);
      if (url.includes("/api/v1/runs")) {
        return Promise.resolve(runsResponse());
      }
      const tenantId = new Headers(init?.headers).get("X-Tenant-ID");
      if (tenantId === tenantB.tenant_id) {
        return tenantBPromise;
      }
      return Promise.resolve(summaryResponse({ totalAgents: 12, totalRuns: 40 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    const queryClient = createTestQueryClient();
    const view = render(
      <Providers tenant={TEST_TENANT} queryClient={queryClient}>
        <OverviewPage />
      </Providers>,
    );
    await screen.findByText("Total Agents");
    expect(within(metric("Total Agents")).getByText("12")).toBeInTheDocument();

    view.rerender(
      <Providers tenant={tenantB} queryClient={queryClient}>
        <OverviewPage />
      </Providers>,
    );

    expect(screen.getByLabelText("Loading Agent Operations")).toBeInTheDocument();
    expect(screen.queryByText("12")).not.toBeInTheDocument();

    resolveTenantB?.(
      summaryResponse({ totalAgents: 3, totalRuns: 4, successRate: 1 }),
    );
    await waitFor(() => {
      expect(within(metric("Total Agents")).getByText("3")).toBeInTheDocument();
    });
  });
});
