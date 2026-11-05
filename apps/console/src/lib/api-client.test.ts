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

  it("returns typed agent data and sends filters as a query string", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    fetchImpl.mockResolvedValue(jsonResponse({ data: fixtureAgentList, meta }));
    const client = createApiClient({ baseUrl: "/api/v1/", fetchImpl });

    const data = await client.listAgents({ status: "pilot", search: "invoice reconciliation" });

    expect(data.registry_total).toBe(2);
    expect(data.items[0]?.read_only).toBe(true);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      "/api/v1/agents?status=pilot&search=invoice+reconciliation",
    );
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
});
