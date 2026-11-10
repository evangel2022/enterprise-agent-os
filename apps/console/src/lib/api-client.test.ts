import { describe, expect, it, vi } from "vitest";

import { ApiError, createApiClient } from "@eaos/api-client";

import { fixtureAgentList } from "../test/fixtures";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const meta = {
  request_id: "request-123",
  timestamp: "2026-11-05T04:30:00Z",
};

describe("typed API client", () => {
  it("parses the readiness error envelope into a degraded report", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockResolvedValue(
      jsonResponse(
        {
          error: {
            code: "dependencies_not_ready",
            message: "One or more required dependencies are unavailable.",
            details: {
              status: "not_ready",
              checks: [
                {
                  name: "opa",
                  status: "down",
                  latency_ms: 2000,
                  detail: "opa did not respond successfully.",
                },
              ],
              checked_at: "2026-11-05T04:30:00Z",
            },
          },
          meta,
        },
        503,
      ),
    );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const readiness = await client.getReadiness();

    expect(readiness.status).toBe("not_ready");
    expect(readiness.checks[0]?.name).toBe("opa");
    expect(fetchImpl).toHaveBeenCalledWith(
      "/api/v1/health/ready",
      expect.objectContaining({ method: "GET" }),
    );
  });

  it("returns the current paginated Agent contract and sends API query parameters", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockResolvedValue(jsonResponse({ data: fixtureAgentList, meta }));
    const client = createApiClient({ baseUrl: "/api/v1/", fetchImpl });

    const data = await client.listAgents({
      status: "draft",
      risk: "high",
      agentType: "workflow",
      cursor: "cursor-1",
      pageSize: 25,
    });

    expect(data.items).toHaveLength(2);
    expect(data.items[0]?.slug).toBe("customer-support-triage");
    expect(data.next_cursor).toBeNull();
    expect(data.has_more).toBe(false);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      "/api/v1/agents?status=draft&risk_level=high&agent_type=workflow&cursor=cursor-1&page_size=25",
    );
  });

  it("returns the current Agent detail shape without a legacy wrapper", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const agent = fixtureAgentList.items[0]!;
    fetchImpl.mockResolvedValue(jsonResponse({ data: agent, meta }));
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const data = await client.getAgent(agent.id);

    expect(data.id).toBe(agent.id);
    expect(data.agent_type).toBe("assistant");
    expect(data.revision).toBe(3);
  });

  it("creates an Agent with POST and the exact create schema", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const created = { ...fixtureAgentList.items[0]!, status: "draft" as const, revision: 1 };
    fetchImpl.mockResolvedValue(jsonResponse({ data: created, meta }, 201));
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const result = await client.createAgent({
      slug: "customer-support-triage",
      name: "Customer Support Triage",
      description: "Classifies support requests.",
      agent_type: "assistant",
      risk_level: "medium",
      config: { schema_version: 1, tags: ["support"] },
    });

    const init = fetchImpl.mock.calls[0]?.[1];
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Content-Type")).toBe("application/json");
    const body = init?.body;
    if (typeof body !== "string") {
      throw new Error("Expected a JSON string request body.");
    }
    expect(JSON.parse(body)).toMatchObject({
      slug: "customer-support-triage",
      agent_type: "assistant",
    });
    expect(result.status).toBe("draft");
  });

  it("activates and disables with strong If-Match revision headers", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const agent = fixtureAgentList.items[0]!;
    fetchImpl
      .mockResolvedValueOnce(
        jsonResponse({ data: { ...agent, status: "active", revision: 2 }, meta }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ data: { ...agent, status: "disabled", revision: 3 }, meta }),
      );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const activated = await client.activateAgent(agent.id, 1);
    const disabled = await client.disableAgent(agent.id, 2);

    expect(activated.status).toBe("active");
    expect(disabled.status).toBe("disabled");
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(`/api/v1/agents/${agent.id}/activate`);
    expect(fetchImpl.mock.calls[0]?.[1]?.method).toBe("POST");
    expect(new Headers(fetchImpl.mock.calls[0]?.[1]?.headers).get("If-Match")).toBe('"agent-r1"');
    expect(new Headers(fetchImpl.mock.calls[1]?.[1]?.headers).get("If-Match")).toBe('"agent-r2"');
  });

  it("updates an Agent with PATCH and the current If-Match revision", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const agent = { ...fixtureAgentList.items[0]!, revision: 8 };
    fetchImpl.mockResolvedValue(jsonResponse({ data: agent, meta }));
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const updated = await client.updateAgent(agent.id, 7, {
      name: "Updated Agent",
      description: "Updated description",
      risk_level: "low",
      config: { schema_version: 1, tags: ["updated"] },
    });

    const init = fetchImpl.mock.calls[0]?.[1];
    expect(init?.method).toBe("PATCH");
    expect(new Headers(init?.headers).get("If-Match")).toBe('"agent-r7"');
    const body = init?.body;
    if (typeof body !== "string") {
      throw new Error("Expected a JSON string request body.");
    }
    expect(JSON.parse(body)).toMatchObject({
      name: "Updated Agent",
      risk_level: "low",
    });
    expect(updated.revision).toBe(8);
  });

  it("archives and restores with reasons, ETags, and event refresh semantics", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const agent = fixtureAgentList.items[0]!;
    fetchImpl
      .mockResolvedValueOnce(
        jsonResponse({ data: { ...agent, status: "archived", revision: 9 }, meta }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ data: { ...agent, status: "draft", revision: 10 }, meta }),
      );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const archived = await client.archiveAgent(agent.id, 8, "Retiring this Agent");
    const restored = await client.restoreAgent(agent.id, 9, "Bringing this Agent back");

    expect(archived.status).toBe("archived");
    expect(restored.status).toBe("draft");
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(`/api/v1/agents/${agent.id}/archive`);
    expect(fetchImpl.mock.calls[1]?.[0]).toBe(`/api/v1/agents/${agent.id}/restore`);
    expect(new Headers(fetchImpl.mock.calls[0]?.[1]?.headers).get("If-Match")).toBe('"agent-r8"');
    const archiveBody = fetchImpl.mock.calls[0]?.[1]?.body;
    if (typeof archiveBody !== "string") {
      throw new Error("Expected a JSON archive body.");
    }
    expect(JSON.parse(archiveBody)).toEqual({ reason: "Retiring this Agent" });
  });

  it("executes an Agent and reads its run history", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const run = {
      id: "55555555-5555-4555-8555-555555555555",
      tenant_id: "11111111-1111-4111-8111-111111111111",
      agent_id: "11111111-1111-4111-8111-111111111111",
      agent_revision: 3,
      actor_user_id: "33333333-3333-4333-8333-333333333333",
      request_id: "request-123",
      trace_id: "66666666-6666-4666-8666-666666666666",
      status: "succeeded",
      input: { message: "Hello EAOS" },
      output: { runtime: "deterministic-echo", message: "Hello EAOS" },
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
      completed_at: "2026-11-08T12:00:00.2Z",
    };
    fetchImpl.mockResolvedValueOnce(jsonResponse({ data: run, meta })).mockResolvedValueOnce(
      jsonResponse({
        data: { items: [run], next_cursor: null, has_more: false },
        meta,
      }),
    );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const executed = await client.executeAgent(run.agent_id, { message: "Hello EAOS" });
    const history = await client.listAgentRuns(run.agent_id, { pageSize: 50 });

    const init = fetchImpl.mock.calls[0]?.[1];
    expect(init?.method).toBe("POST");
    const body = init?.body;
    if (typeof body !== "string") {
      throw new Error("Expected a JSON execution body.");
    }
    expect(JSON.parse(body)).toEqual({ input: { message: "Hello EAOS" } });
    expect(executed.status).toBe("succeeded");
    expect(history.items[0]?.id).toBe(run.id);
    expect(fetchImpl.mock.calls[1]?.[0]).toBe(`/api/v1/agents/${run.agent_id}/runs?page_size=50`);
  });

  it("sends an optional idempotency key and reads global Runs", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const run = {
      id: "55555555-5555-4555-8555-555555555555",
      tenant_id: "11111111-1111-4111-8111-111111111111",
      agent_id: "11111111-1111-4111-8111-111111111111",
      agent_revision: 3,
      actor_user_id: "33333333-3333-4333-8333-333333333333",
      request_id: "request-123",
      trace_id: "66666666-6666-4666-8666-666666666666",
      status: "failed",
      input: { message: "Hello EAOS" },
      output: null,
      error: { code: "execution_interrupted_outcome_unknown", message: "Outcome unknown." },
      provider: "deepseek",
      model: "deepseek-flash",
      provider_request_id: "provider-request-1",
      prompt_tokens: 10,
      completion_tokens: 4,
      total_tokens: 14,
      latency_ms: 123,
      created_at: "2026-11-08T12:00:00Z",
      started_at: "2026-11-08T12:00:00.1Z",
      completed_at: "2026-11-08T12:00:00.2Z",
    };
    fetchImpl
      .mockResolvedValueOnce(jsonResponse({ data: run, meta }))
      .mockResolvedValueOnce(jsonResponse({ data: run, meta }))
      .mockResolvedValueOnce(
        jsonResponse({ data: { items: [run], next_cursor: null, has_more: false }, meta }),
      )
      .mockResolvedValueOnce(jsonResponse({ data: run, meta }));
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    await client.executeAgent(run.agent_id, { message: "Hello EAOS" }, { idempotencyKey: "key-1" });
    await client.executeAgent(run.agent_id, { message: "Hello EAOS" });
    await client.listRuns({
      agentId: run.agent_id,
      status: "failed",
      cursor: "cursor-1",
      pageSize: 10,
    });
    await client.getRun(run.id);

    const firstHeaders = new Headers(fetchImpl.mock.calls[0]?.[1]?.headers);
    const secondHeaders = new Headers(fetchImpl.mock.calls[1]?.[1]?.headers);
    expect(firstHeaders.get("Idempotency-Key")).toBe("key-1");
    expect(secondHeaders.get("Idempotency-Key")).toBeNull();
    expect(fetchImpl.mock.calls[2]?.[0]).toBe(
      `/api/v1/runs?agent_id=${run.agent_id}&status=failed&cursor=cursor-1&page_size=10`,
    );
    expect(fetchImpl.mock.calls[3]?.[0]).toBe(`/api/v1/runs/${run.id}`);
  });

  it("loads the real Agent event timeline", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const event = {
      id: "44444444-4444-4444-8444-444444444444",
      agent_id: "11111111-1111-4111-8111-111111111111",
      actor_user_id: "33333333-3333-4333-8333-333333333333",
      action: "updated",
      from_status: "draft",
      to_status: "active",
      reason: "Promote to active",
      revision: 8,
      request_id: "request-123",
      occurred_at: "2026-11-08T12:00:00Z",
      metadata: {},
    };
    fetchImpl.mockResolvedValue(
      jsonResponse({
        data: { items: [event], next_cursor: null, has_more: false },
        meta,
      }),
    );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const events = await client.listAgentEvents(event.agent_id, { pageSize: 50 });

    expect(events.items[0]?.action).toBe("updated");
    expect(events.items[0]?.revision).toBe(8);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      `/api/v1/agents/${event.agent_id}/events?page_size=50`,
    );
  });

  it("surfaces an events permission denial as a structured error", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockResolvedValue(
      jsonResponse(
        {
          error: {
            code: "permission_denied",
            message: "The requested operation is not permitted.",
            details: null,
          },
          meta,
        },
        403,
      ),
    );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    await expect(
      client.listAgentEvents("11111111-1111-4111-8111-111111111111"),
    ).rejects.toMatchObject({
      status: 403,
      code: "permission_denied",
    });
  });

  it("surfaces duplicate slug and revision conflict API errors", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl
      .mockResolvedValueOnce(
        jsonResponse(
          {
            error: { code: "agent_slug_conflict", message: "Slug exists.", details: null },
            meta,
          },
          409,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse(
          {
            error: {
              code: "agent_revision_conflict",
              message: "Revision is stale.",
              details: { current_revision: 2, etag: '"agent-r2"' },
            },
            meta,
          },
          412,
        ),
      );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });
    const agent = fixtureAgentList.items[0]!;

    await expect(
      client.createAgent({
        slug: "duplicate",
        name: "Duplicate",
        description: "",
        agent_type: "assistant",
        risk_level: "low",
        config: { schema_version: 1 },
      }),
    ).rejects.toMatchObject({ status: 409, code: "agent_slug_conflict" });
    await expect(client.activateAgent(agent.id, 1)).rejects.toMatchObject({
      status: 412,
      code: "agent_revision_conflict",
      details: { current_revision: 2 },
    });
  });

  it("requests and parses the tenant Operations summary contract", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockResolvedValue(
      jsonResponse({
        data: {
          generated_at: "2026-11-09T12:00:00Z",
          window: "30d",
          window_start: "2026-10-10T12:00:00Z",
          window_end: "2026-11-09T12:00:00Z",
          agents: { draft: 4, active: 12, disabled: 2, archived: 1, total: 19 },
          runs: {
            total: 42,
            queued: 2,
            running: 1,
            succeeded: 30,
            failed: 9,
            unknown_outcome: 3,
            before_dispatch_interrupted: 2,
            other_failed: 4,
            terminal_total: 39,
            success_rate: 30 / 39,
            failure_rate: 9 / 39,
            rate_denominator: "succeeded + failed",
          },
          trend: [
            {
              date: "2026-11-08",
              total: 5,
              succeeded: 3,
              failed: 2,
              unknown_outcome: 1,
              before_dispatch_interrupted: 0,
            },
          ],
        },
        meta,
      }),
    );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const data = await client.getOperationsSummary("30d");

    expect(data.agents.total).toBe(19);
    expect(data.runs.unknown_outcome).toBe(3);
    expect(data.runs.terminal_total).toBe(39);
    expect(data.trend[0]?.date).toBe("2026-11-08");
    expect(fetchImpl.mock.calls[0]?.[0]).toBe("/api/v1/operations/summary?window=30d");
  });

  it("throws a structured ApiError for API failures", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockResolvedValue(
      jsonResponse(
        {
          error: {
            code: "agent_not_found",
            message: "Agent not found.",
            details: null,
          },
          meta,
        },
        404,
      ),
    );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    await expect(client.getAgent("missing-agent")).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      code: "agent_not_found",
      requestId: "request-123",
    });
  });

  it("rejects a response that does not match the published contract", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockResolvedValue(jsonResponse({ data: { items: "invalid" }, meta }));
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    const promise = client.listAgents();
    await expect(promise).rejects.toBeInstanceOf(ApiError);
    await expect(promise).rejects.toMatchObject({ code: "invalid_api_response" });
  });

  it("turns transport failures into a network_error", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockRejectedValue(new TypeError("fetch failed"));
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    await expect(client.getLiveness()).rejects.toMatchObject({
      code: "network_error",
      status: 0,
    });
  });

  it("preserves an ApiError thrown by a token guard fetch implementation", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockRejectedValue(
      new ApiError(401, "authentication_required", "Sign in is required."),
    );
    const client = createApiClient({ baseUrl: "/api/v1", fetchImpl });

    await expect(client.getLiveness()).rejects.toMatchObject({
      name: "ApiError",
      code: "authentication_required",
      status: 401,
    });
  });
});
