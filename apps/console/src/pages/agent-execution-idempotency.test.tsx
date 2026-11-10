import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@eaos/ui";

import type { ExecutionRun } from "@eaos/api-client";
import { AuthSessionProvider } from "../auth/auth-session";
import { AgentDetailPage } from "./agent-detail-page";
import { queryKeys } from "../lib/queries";
import { TenantContextProvider } from "../tenants/tenant-context";
import { fixtureAgentList } from "../test/fixtures";
import {
  createTestQueryClient,
  TEST_TENANT,
  TEST_TENANT_ID,
} from "../test/render";

const agent = fixtureAgentList.items[0]!;

const unknownRun: ExecutionRun = {
  id: "88888888-8888-4888-8888-888888888888",
  tenant_id: "11111111-1111-4111-8111-111111111111",
  agent_id: agent.id,
  agent_revision: 3,
  actor_user_id: "33333333-3333-4333-8333-333333333333",
  request_id: "request-unknown",
  trace_id: "99999999-9999-4999-8999-999999999999",
  status: "failed",
  input: { message: "Previous execution" },
  output: null,
  error: {
    code: "execution_interrupted_outcome_unknown",
    message: "Outcome unknown.",
  },
  created_at: "2026-11-08T12:00:00Z",
  started_at: "2026-11-08T12:00:00.1Z",
  completed_at: "2026-11-08T12:00:00.2Z",
};

const createdRun: ExecutionRun = {
  ...unknownRun,
  id: "77777777-7777-4777-8777-777777777777",
  status: "succeeded",
  error: null,
  output: { runtime: "deterministic-echo" },
};

function requestUrl(input: RequestInfo | URL): string {
  if (typeof input === "string") {
    return input;
  }
  return input instanceof URL ? input.toString() : input.url;
}

function response(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function errorResponse(): Response {
  return new Response(
    JSON.stringify({
      error: {
        code: "internal_error",
        message: "History check failed.",
        details: null,
      },
      meta: { request_id: "request-check", timestamp: "2026-11-08T12:00:00Z" },
    }),
    { status: 500, headers: { "Content-Type": "application/json" } },
  );
}

function historyEnvelope(found: boolean) {
  return response({
    data: {
      items: found ? [unknownRun] : [],
      next_cursor: null,
      has_more: false,
    },
    meta: { request_id: "request-history", timestamp: "2026-11-08T12:00:00Z" },
  });
}

function executionFetchMock({ found = true }: { found?: boolean } = {}) {
  return vi.fn<typeof fetch>((input) => {
    const url = requestUrl(input);
    if (url.includes("/api/v1/runs?") && url.includes("status=failed")) {
      return Promise.resolve(historyEnvelope(found));
    }
    if (url.endsWith(`/agents/${agent.id}/execute`)) {
      return Promise.resolve(
        response({
          data: createdRun,
          meta: {
            request_id: "request-execute",
            timestamp: "2026-11-08T12:00:00Z",
          },
        }),
      );
    }
    return Promise.resolve(errorResponse());
  });
}

function renderWithExecutionProviders(
  fetchMock: typeof fetch,
  { cachedFound = false }: { cachedFound?: boolean } = {},
) {
  vi.stubGlobal("fetch", fetchMock);
  const queryClient = createTestQueryClient();
  queryClient.setQueryData(queryKeys.agentForTenant(TEST_TENANT_ID, agent.id), agent);
  queryClient.setQueryData(queryKeys.agentRuns(TEST_TENANT_ID, agent.id), {
    items: [unknownRun],
    next_cursor: null,
    has_more: false,
  });
  // Stale cache is deliberately present: every click must bypass it.
  queryClient.setQueryData(queryKeys.unknownOutcomeCheck(TEST_TENANT_ID, agent.id), {
    pages: [
      {
        items: cachedFound ? [unknownRun] : [],
        next_cursor: null,
        has_more: false,
      },
    ],
    pageParams: [null],
  });
  queryClient.setQueryData(
    queryKeys.agentEvents(TEST_TENANT_ID, agent.id),
    { items: [], next_cursor: null, has_more: false },
  );

  render(
    <QueryClientProvider client={queryClient}>
      <TenantContextProvider
        value={{
          tenant: TEST_TENANT,
          tenants: [TEST_TENANT],
          selectTenant: () => undefined,
        }}
      >
        <AuthSessionProvider accessToken="test-token" onUnauthorized={() => undefined}>
          <TooltipProvider>
            <MemoryRouter initialEntries={[`/agents/${agent.id}`]}>
              <Routes>
                <Route path="/agents/:agentId" element={<AgentDetailPage />} />
              </Routes>
            </MemoryRouter>
          </TooltipProvider>
        </AuthSessionProvider>
      </TenantContextProvider>
    </QueryClientProvider>,
  );
}

async function openUnknownRiskDialog() {
  const user = userEvent.setup();
  await screen.findByRole("heading", { name: "Customer Support Triage" });
  await user.click(screen.getByRole("button", { name: "Execute" }));
  await user.click(screen.getByRole("button", { name: "Run execution" }));
  await screen.findByRole("heading", { name: "Previous execution outcome is unknown" });
  return user;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Agent execution unknown-outcome gate", () => {
  it("sends the confirmed execution with one Idempotency-Key", async () => {
    const fetchMock = executionFetchMock();
    renderWithExecutionProviders(fetchMock);
    const user = await openUnknownRiskDialog();
    await user.click(screen.getByRole("button", { name: "Execute anyway" }));

    await waitFor(() => {
      const executeCall = fetchMock.mock.calls.find(([url]) =>
        requestUrl(url).endsWith(`/agents/${agent.id}/execute`),
      );
      expect(executeCall).toBeDefined();
      const headers = new Headers(executeCall?.[1]?.headers);
      expect(headers.get("Idempotency-Key")).toBeTruthy();
      expect(headers.get("X-Tenant-ID")).toBe(TEST_TENANT_ID);
      expect(headers.get("Authorization")).toBe("Bearer test-token");
    });
  });

  it("does not send any execution request when the risk dialog is canceled", async () => {
    const fetchMock = executionFetchMock();
    renderWithExecutionProviders(fetchMock);
    const user = await openUnknownRiskDialog();
    await user.click(screen.getByRole("button", { name: "Cancel" }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([url]) =>
          requestUrl(url).endsWith(`/agents/${agent.id}/execute`),
        ),
      ).toBe(false);
    });
  });

  it("blocks execution when the fresh history check is incomplete", async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(errorResponse());
    renderWithExecutionProviders(fetchMock);

    const user = userEvent.setup();
    await screen.findByRole("heading", { name: "Customer Support Triage" });
    await user.click(screen.getByRole("button", { name: "Execute" }));
    await user.click(screen.getByRole("button", { name: "Run execution" }));

    expect((await screen.findAllByText(/本次执行已阻止/)).length).toBeGreaterThan(0);
    expect(
      fetchMock.mock.calls.some(([url]) =>
        requestUrl(url).endsWith(`/agents/${agent.id}/execute`),
      ),
    ).toBe(false);
  });

  it("uses a fresh check rather than a cached NOT_FOUND result", async () => {
    const fetchMock = executionFetchMock({ found: true });
    renderWithExecutionProviders(fetchMock);

    const user = userEvent.setup();
    await screen.findByRole("heading", { name: "Customer Support Triage" });
    await user.click(screen.getByRole("button", { name: "Execute" }));
    await user.click(screen.getByRole("button", { name: "Run execution" }));

    await screen.findByRole("heading", {
      name: "Previous execution outcome is unknown",
    });
    const historyCalls = fetchMock.mock.calls.filter(([url]) =>
      requestUrl(url).includes("status=failed"),
    );
    expect(historyCalls).toHaveLength(1);
  });

  it("uses a fresh NOT_FOUND result rather than a cached FOUND result", async () => {
    const fetchMock = executionFetchMock({ found: false });
    renderWithExecutionProviders(fetchMock, { cachedFound: true });

    const user = userEvent.setup();
    await screen.findByRole("heading", { name: "Customer Support Triage" });
    await user.click(screen.getByRole("button", { name: "Execute" }));
    await user.click(screen.getByRole("button", { name: "Run execution" }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([url]) =>
          requestUrl(url).endsWith(`/agents/${agent.id}/execute`),
        ),
      ).toBe(true);
    });
    expect(
      screen.queryByRole("heading", {
        name: "Previous execution outcome is unknown",
      }),
    ).not.toBeInTheDocument();
  });

  it("does not start duplicate checks or executions from repeated clicks", async () => {
    let resolveHistory: ((value: Response) => void) | undefined;
    const historyPromise = new Promise<Response>((resolve) => {
      resolveHistory = resolve;
    });
    const fetchMock = vi.fn<typeof fetch>((input) => {
      const url = requestUrl(input);
      if (url.includes("/api/v1/runs?") && url.includes("status=failed")) {
        return historyPromise;
      }
      return Promise.resolve(
        response({
          data: createdRun,
          meta: { request_id: "request-execute", timestamp: "2026-11-08T12:00:00Z" },
        }),
      );
    });
    renderWithExecutionProviders(fetchMock);

    const user = userEvent.setup();
    await screen.findByRole("heading", { name: "Customer Support Triage" });
    await user.click(screen.getByRole("button", { name: "Execute" }));
    const runButton = screen.getByRole("button", { name: "Run execution" });
    await user.click(runButton);
    await user.click(runButton);

    expect(
      fetchMock.mock.calls.filter(([url]) =>
        requestUrl(url).includes("status=failed"),
      ),
    ).toHaveLength(1);
    expect(
      fetchMock.mock.calls.some(([url]) =>
        requestUrl(url).endsWith(`/agents/${agent.id}/execute`),
      ),
    ).toBe(false);

    resolveHistory?.(historyEnvelope(true));
    await screen.findByRole("heading", {
      name: "Previous execution outcome is unknown",
    });
  });
});
