import { useQuery } from "@tanstack/react-query";
import { Building2 } from "lucide-react";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useAuth } from "react-oidc-context";

import { createApiClient, type TenantMembershipSummary } from "@eaos/api-client";
import { Button, Card, CardContent, LoadingState } from "@eaos/ui";

import { useAuthSession } from "../auth/auth-session";
import { BrandMark } from "../components/layout/brand-mark";
import { API_BASE_URL } from "../lib/api";
import { createAuthFetch } from "../lib/auth-fetch";

const TENANT_STORAGE_KEY = "eaos.tenant.id";
export const tenantDiscoveryQueryKey = ["tenants", "discovery"] as const;

export interface TenantSelection {
  tenant: TenantMembershipSummary;
  tenants: TenantMembershipSummary[];
  selectTenant: (tenantId: string) => void;
}

const TenantContext = createContext<TenantSelection | undefined>(undefined);

function readStoredTenantId(): string | undefined {
  try {
    return window.sessionStorage.getItem(TENANT_STORAGE_KEY) ?? undefined;
  } catch {
    return undefined;
  }
}

function storeTenantId(tenantId: string | undefined): void {
  try {
    if (tenantId) {
      window.sessionStorage.setItem(TENANT_STORAGE_KEY, tenantId);
    } else {
      window.sessionStorage.removeItem(TENANT_STORAGE_KEY);
    }
  } catch {
    // Session storage is an enhancement; the in-memory tenant remains authoritative.
  }
}

export function clearTenantSelection(): void {
  storeTenantId(undefined);
}

export function useTenantContext(): TenantSelection | undefined {
  return useContext(TenantContext);
}

export function TenantContextProvider({
  value,
  children,
}: {
  value: TenantSelection;
  children: ReactNode;
}) {
  return <TenantContext.Provider value={value}>{children}</TenantContext.Provider>;
}

function TenantStatusPage({
  title,
  description,
  onRetry,
}: {
  title: string;
  description: string;
  onRetry?: () => void;
}) {
  const auth = useAuth();

  return (
    <main className="flex min-h-dvh items-center justify-center bg-canvas px-4 py-10 text-ink">
      <div className="w-full max-w-[460px]">
        <div className="mb-8 flex items-center gap-3">
          <BrandMark />
          <div>
            <p className="text-[15px] font-semibold tracking-[-0.02em]">Enterprise Agent OS</p>
            <p className="mt-0.5 text-[11px] font-medium uppercase tracking-[0.08em] text-ink-subtle">
              Governance console
            </p>
          </div>
        </div>
        <Card>
          <CardContent className="space-y-4 p-6">
            <div className="flex size-10 items-center justify-center rounded-full bg-warning-soft text-warning">
              <Building2 className="size-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-[20px] font-semibold tracking-[-0.02em]">{title}</h1>
              <p className="mt-1.5 text-[13px] leading-5 text-ink-muted">{description}</p>
            </div>
            <div className="flex gap-2">
              {onRetry ? (
                <Button variant="secondary" onClick={onRetry}>
                  Try again
                </Button>
              ) : null}
              <Button
                variant="ghost"
                onClick={() => {
                  void auth.signoutRedirect();
                }}
              >
                Sign out
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}

export function TenantProvider({ children }: { children: ReactNode }) {
  const { accessToken, onUnauthorized } = useAuthSession();
  const [preferredTenantId, setPreferredTenantId] = useState<string | undefined>(
    readStoredTenantId,
  );

  const discoveryApi = useMemo(
    () =>
      createApiClient({
        baseUrl: API_BASE_URL,
        fetchImpl: createAuthFetch({ accessToken, onUnauthorized }),
      }),
    [accessToken, onUnauthorized],
  );

  const tenantsQuery = useQuery({
    queryKey: tenantDiscoveryQueryKey,
    queryFn: ({ signal }) => discoveryApi.getMyTenants({ signal }),
    enabled: Boolean(accessToken),
    staleTime: 30_000,
  });

  const tenants = tenantsQuery.data?.items ?? [];
  const currentTenant =
    tenants.find((tenant) => tenant.tenant_id === preferredTenantId) ?? tenants[0];

  useEffect(() => {
    storeTenantId(currentTenant?.tenant_id);
  }, [currentTenant?.tenant_id]);

  const selectTenant = (tenantId: string) => {
    if (!tenants.some((tenant) => tenant.tenant_id === tenantId)) {
      return;
    }
    setPreferredTenantId(tenantId);
    storeTenantId(tenantId);
  };

  if (tenantsQuery.isPending) {
    return (
      <main className="flex min-h-dvh items-center justify-center bg-canvas px-4 text-ink">
        <div className="w-full max-w-[360px] text-center">
          <div className="mb-6 flex justify-center">
            <BrandMark />
          </div>
          <LoadingState label="Loading tenant access…" />
        </div>
      </main>
    );
  }

  if (tenantsQuery.isError) {
    return (
      <TenantStatusPage
        title="Tenant access could not be loaded"
        description="The Console could not load your active tenant memberships. Retry after checking the API connection."
        onRetry={() => void tenantsQuery.refetch()}
      />
    );
  }

  if (!currentTenant) {
    return (
      <TenantStatusPage
        title="No tenant access"
        description="Your account has no active tenant membership. Ask an administrator to grant tenant access before using the Console."
      />
    );
  }

  return (
    <TenantContext.Provider
      value={{
        tenant: currentTenant,
        tenants,
        selectTenant,
      }}
    >
      {children}
    </TenantContext.Provider>
  );
}
