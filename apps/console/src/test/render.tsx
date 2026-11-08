import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderOptions } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { TooltipProvider } from "@eaos/ui";

import { TenantContextProvider } from "../tenants/tenant-context";

export const TEST_TENANT_ID = "11111111-1111-1111-1111-111111111111";
export const TEST_TENANT = {
  tenant_id: TEST_TENANT_ID,
  tenant_slug: "test-tenant",
  tenant_name: "Test Tenant",
  role: "owner" as const,
};

export function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity, staleTime: Infinity },
      mutations: { retry: false },
    },
  });
}

interface WrapperOptions extends Omit<RenderOptions, "wrapper"> {
  route?: string;
  queryClient?: QueryClient;
}

export function renderWithProviders(
  ui: ReactElement,
  { route = "/", queryClient = createTestQueryClient(), ...options }: WrapperOptions = {},
) {
  function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>
        <TenantContextProvider
          value={{
            tenant: TEST_TENANT,
            tenants: [TEST_TENANT],
            selectTenant: () => undefined,
          }}
        >
          <TooltipProvider>
            <MemoryRouter initialEntries={[route]}>{children}</MemoryRouter>
          </TooltipProvider>
        </TenantContextProvider>
      </QueryClientProvider>
    );
  }

  return { ...render(ui, { wrapper: Wrapper, ...options }), queryClient };
}
