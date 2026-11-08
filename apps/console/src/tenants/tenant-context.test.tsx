import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AuthSessionProvider } from "../auth/auth-session";
import { createTestQueryClient } from "../test/render";
import { TenantProvider, tenantDiscoveryQueryKey, useTenantContext } from "./tenant-context";

const TENANT_A = {
  tenant_id: "11111111-1111-1111-1111-111111111111",
  tenant_slug: "tenant-a",
  tenant_name: "Tenant A",
  role: "owner" as const,
};
const TENANT_B = {
  tenant_id: "22222222-2222-2222-2222-222222222222",
  tenant_slug: "tenant-b",
  tenant_name: "Tenant B",
  role: "viewer" as const,
};

function TenantProbe() {
  const context = useTenantContext();
  if (!context) {
    return <span>No tenant context</span>;
  }
  return (
    <div>
      <span>{context.tenant.tenant_name}</span>
      <button onClick={() => context.selectTenant(TENANT_B.tenant_id)}>Switch tenant</button>
    </div>
  );
}

function renderTenantProvider(tenantId: string | null = null) {
  if (tenantId) {
    window.sessionStorage.setItem("eaos.tenant.id", tenantId);
  } else {
    window.sessionStorage.removeItem("eaos.tenant.id");
  }
  const queryClient = createTestQueryClient();
  queryClient.setQueryData(tenantDiscoveryQueryKey, {
    items: [TENANT_A, TENANT_B],
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <AuthSessionProvider accessToken="test-token" onUnauthorized={() => undefined}>
        <TenantProvider>
          <TenantProbe />
        </TenantProvider>
      </AuthSessionProvider>
    </QueryClientProvider>,
  );
}

describe("TenantProvider", () => {
  it("auto-selects the first tenant and persists it in session storage", () => {
    renderTenantProvider();

    expect(screen.getByText("Tenant A")).toBeInTheDocument();
    expect(window.sessionStorage.getItem("eaos.tenant.id")).toBe(TENANT_A.tenant_id);
  });

  it("uses a persisted tenant and switches tenant context", () => {
    renderTenantProvider(TENANT_A.tenant_id);

    expect(screen.getByText("Tenant A")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Switch tenant" }));

    expect(screen.getByText("Tenant B")).toBeInTheDocument();
    expect(window.sessionStorage.getItem("eaos.tenant.id")).toBe(TENANT_B.tenant_id);
  });

  it("ignores a persisted tenant that is no longer accessible", () => {
    renderTenantProvider("33333333-3333-3333-3333-333333333333");

    expect(screen.getByText("Tenant A")).toBeInTheDocument();
    expect(window.sessionStorage.getItem("eaos.tenant.id")).toBe(TENANT_A.tenant_id);
  });
});
