import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@eaos/api-client";

import { createAuthFetch } from "./auth-fetch";

function response(status = 200): Response {
  return new Response(JSON.stringify({ data: {} }), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("authenticated fetch", () => {
  it("refuses a protected request without a token and does not call fetch", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const authFetch = createAuthFetch({ accessToken: undefined });
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;

    try {
      const promise = authFetch("/api/v1/agents");
      await expect(promise).rejects.toMatchObject({
        name: "ApiError",
        status: 401,
        code: "authentication_required",
      });
      expect(fetchImpl).not.toHaveBeenCalled();
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("allows the public health endpoint without a token", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(response());
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;

    try {
      const authFetch = createAuthFetch({ accessToken: undefined });
      const result = await authFetch("/api/v1/health");

      expect(result.status).toBe(200);
      expect(fetchImpl).toHaveBeenCalledOnce();
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("adds Bearer and tenant headers and preserves existing request headers", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(response());
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;

    try {
      const authFetch = createAuthFetch({
        accessToken: "token-value",
        tenantId: "tenant-123",
      });
      await authFetch("/api/v1/agents", {
        headers: { "X-Request-ID": "request-123", Accept: "application/json" },
      });

      const init = fetchImpl.mock.calls[0]?.[1];
      const headers = new Headers(init?.headers);
      expect(headers.get("Authorization")).toBe("Bearer token-value");
      expect(headers.get("X-Tenant-ID")).toBe("tenant-123");
      expect(headers.get("X-Request-ID")).toBe("request-123");
      expect(headers.get("Accept")).toBe("application/json");
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("adds the tenant header to global Runs requests", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(response());
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;

    try {
      const authFetch = createAuthFetch({
        accessToken: "token-value",
        tenantId: "tenant-123",
      });
      await authFetch("/api/v1/runs");

      const init = fetchImpl.mock.calls[0]?.[1];
      const headers = new Headers(init?.headers);
      expect(headers.get("Authorization")).toBe("Bearer token-value");
      expect(headers.get("X-Tenant-ID")).toBe("tenant-123");
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("does not attach a tenant header to tenant discovery", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(response());
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;

    try {
      const authFetch = createAuthFetch({
        accessToken: "token-value",
        tenantId: "tenant-123",
      });
      await authFetch("/api/v1/me/tenants");

      const init = fetchImpl.mock.calls[0]?.[1];
      const headers = new Headers(init?.headers);
      expect(headers.get("X-Tenant-ID")).toBeNull();
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("refuses tenant-scoped requests without a selected tenant", async () => {
    const fetchImpl = vi.fn<typeof fetch>();
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;

    try {
      const authFetch = createAuthFetch({ accessToken: "token-value" });
      await expect(authFetch("/api/v1/agents")).rejects.toMatchObject({
        name: "ApiError",
        status: 400,
        code: "tenant_selection_required",
      });
      expect(fetchImpl).not.toHaveBeenCalled();
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("notifies once on 401 and lets the API client produce its ApiError", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(response(401));
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;
    const onUnauthorized = vi.fn();

    try {
      const authFetch = createAuthFetch({
        accessToken: "token-value",
        tenantId: "tenant-123",
        onUnauthorized,
      });
      const result = await authFetch("/api/v1/agents");

      expect(result.status).toBe(401);
      expect(onUnauthorized).toHaveBeenCalledTimes(1);
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("does not clear the session for 403", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(response(403));
    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchImpl;
    const onUnauthorized = vi.fn();

    try {
      const authFetch = createAuthFetch({
        accessToken: "token-value",
        tenantId: "tenant-123",
        onUnauthorized,
      });
      const result = await authFetch("/api/v1/agents");

      expect(result.status).toBe(403);
      expect(onUnauthorized).not.toHaveBeenCalled();
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  it("lets ApiError from the token guard pass through the API client unchanged", async () => {
    const guard = createAuthFetch({ accessToken: undefined });
    const originalFetch = globalThis.fetch;
    globalThis.fetch = vi.fn();

    try {
      await expect(guard("/api/v1/agents")).rejects.toBeInstanceOf(ApiError);
    } finally {
      globalThis.fetch = originalFetch;
    }
  });
});
