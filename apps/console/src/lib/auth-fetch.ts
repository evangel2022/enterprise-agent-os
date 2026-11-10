import { ApiError } from "@eaos/api-client";

interface AuthFetchOptions {
  accessToken: string | undefined;
  tenantId?: string | undefined;
  onUnauthorized?: () => void;
}

const publicPaths = new Set(["/api/v1/health", "/api/v1/health/ready"]);
const tenantExemptPrefixes = ["/api/v1/me"];

function requestPath(input: RequestInfo | URL): string {
  const value = input instanceof Request ? input.url : String(input);
  try {
    return new URL(value, window.location.origin).pathname;
  } catch {
    return value;
  }
}

export function createAuthFetch({
  accessToken,
  tenantId,
  onUnauthorized,
}: AuthFetchOptions): typeof fetch {
  let unauthorizedNotified = false;

  return async (input, init) => {
    const path = requestPath(input);
    const isPublic = publicPaths.has(path);
    const isTenantScoped =
      path.startsWith("/api/v1/agents") || path.startsWith("/api/v1/runs");
    const isTenantExempt = tenantExemptPrefixes.some((prefix) => path.startsWith(prefix));

    if (!accessToken && !isPublic) {
      throw new ApiError(
        401,
        "authentication_required",
        "Sign in is required before calling a protected EAOS API.",
      );
    }
    if (isTenantScoped && !tenantId) {
      throw new ApiError(
        400,
        "tenant_selection_required",
        "Select a tenant before calling this API.",
      );
    }

    const headers = new Headers(init?.headers);
    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
    }
    if (tenantId && !isTenantExempt && !isPublic) {
      headers.set("X-Tenant-ID", tenantId);
    }

    const response = await globalThis.fetch(input, {
      ...init,
      headers,
    });

    if (response.status === 401 && !unauthorizedNotified) {
      unauthorizedNotified = true;
      onUnauthorized?.();
    }

    return response;
  };
}
