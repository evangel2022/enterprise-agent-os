import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type InfiniteData,
} from "@tanstack/react-query";
import type {
  AgentStatus,
  Agent,
  AgentCreateInput,
  AgentEventListData,
  AgentListData,
  AgentUpdateInput,
  ExecutionRun,
  ExecutionRunListData,
  ReadinessData,
} from "@eaos/api-client";

import { createApiClient } from "@eaos/api-client";
import { useMemo } from "react";

import { useAuthSession } from "../auth/auth-session";
import { useTenantContext } from "../tenants/tenant-context";
import { API_BASE_URL } from "./api";
import { createAuthFetch } from "./auth-fetch";

export function useApiClient() {
  const { accessToken, onUnauthorized } = useAuthSession();
  const tenantId = useTenantContext()?.tenant.tenant_id;

  return useMemo(
    () =>
      createApiClient({
        baseUrl: API_BASE_URL,
        fetchImpl: createAuthFetch({ accessToken, tenantId, onUnauthorized }),
      }),
    [accessToken, onUnauthorized, tenantId],
  );
}

export const queryKeys = {
  readiness: ["health", "readiness"] as const,
  liveness: ["health", "liveness"] as const,
  agents: ["agents", "inventory"] as const,
  agentsForTenant: (tenantId: string) => [...queryKeys.agents, tenantId] as const,
  agent: (agentId: string) => ["agents", agentId] as const,
  agentForTenant: (tenantId: string, agentId: string) =>
    [...queryKeys.agent(agentId), tenantId] as const,
  agentEvents: (tenantId: string, agentId: string) =>
    ["agents", agentId, "events", tenantId] as const,
  agentRuns: (tenantId: string, agentId: string) => ["agents", agentId, "runs", tenantId] as const,
};

export function useReadinessQuery() {
  const api = useApiClient();
  return useQuery<ReadinessData>({
    queryKey: queryKeys.readiness,
    queryFn: ({ signal }) => api.getReadiness({ signal }),
    refetchInterval: 30_000,
  });
}

export function useLivenessQuery() {
  const api = useApiClient();
  return useQuery({
    queryKey: queryKeys.liveness,
    queryFn: ({ signal }) => api.getLiveness({ signal }),
    staleTime: 60_000,
  });
}

export function useAgentsQuery() {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useInfiniteQuery({
    queryKey: queryKeys.agentsForTenant(tenantId ?? "no-tenant"),
    queryFn: ({ pageParam, signal }) =>
      api.listAgents(
        {
          cursor: pageParam ?? undefined,
        },
        { signal },
      ),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) =>
      lastPage.has_more && lastPage.next_cursor ? lastPage.next_cursor : undefined,
    enabled: Boolean(tenantId),
  });
}

export function useAgentQuery(agentId: string | undefined) {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useQuery<Agent>({
    queryKey: queryKeys.agentForTenant(tenantId ?? "no-tenant", agentId ?? "unknown"),
    queryFn: ({ signal }) => {
      if (!agentId) {
        throw new Error("An agent identifier is required");
      }
      return api.getAgent(agentId, { signal });
    },
    enabled: Boolean(agentId && tenantId),
  });
}

export function useCreateAgentMutation() {
  const api = useApiClient();
  const queryClient = useQueryClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;

  return useMutation({
    mutationFn: (input: AgentCreateInput) => {
      if (!tenantId) {
        throw new Error("A tenant must be selected before creating an Agent.");
      }
      return api.createAgent(input);
    },
    onSuccess: (agent) => {
      if (!tenantId) {
        return;
      }
      syncAgentCaches(queryClient, tenantId, agent);
    },
  });
}

function replaceAgentInPages(
  current: InfiniteData<AgentListData> | undefined,
  agent: Agent,
): InfiniteData<AgentListData> | undefined {
  if (!current) {
    return current;
  }
  return {
    ...current,
    pages: current.pages.map((page) => ({
      ...page,
      items: page.items.map((item) => (item.id === agent.id ? agent : item)),
    })),
  };
}

function syncAgentCaches(
  queryClient: ReturnType<typeof useQueryClient>,
  tenantId: string,
  agent: Agent,
): void {
  queryClient.setQueryData(queryKeys.agentForTenant(tenantId, agent.id), agent);
  queryClient.setQueriesData<InfiniteData<AgentListData>>(
    { queryKey: queryKeys.agentsForTenant(tenantId) },
    (current) => replaceAgentInPages(current, agent),
  );
  void queryClient.invalidateQueries({
    queryKey: queryKeys.agentsForTenant(tenantId),
  });
  void queryClient.invalidateQueries({
    queryKey: queryKeys.agentEvents(tenantId, agent.id),
  });
}

export type AgentLifecycleAction = "activate" | "disable";

export function useAgentLifecycleMutation() {
  const api = useApiClient();
  const queryClient = useQueryClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;

  return useMutation({
    mutationFn: ({ agent, action }: { agent: Agent; action: AgentLifecycleAction }) => {
      if (!tenantId) {
        throw new Error("A tenant must be selected before changing an Agent.");
      }
      return action === "activate"
        ? api.activateAgent(agent.id, agent.revision)
        : api.disableAgent(agent.id, agent.revision);
    },
    onSuccess: (agent) => {
      if (!tenantId) {
        return;
      }
      syncAgentCaches(queryClient, tenantId, agent);
    },
  });
}

export function useAgentRunsQuery(agentId: string | undefined) {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useQuery<ExecutionRunListData>({
    queryKey: queryKeys.agentRuns(tenantId ?? "no-tenant", agentId ?? "unknown"),
    queryFn: ({ signal }) => {
      if (!agentId) {
        throw new Error("An agent identifier is required");
      }
      return api.listAgentRuns(agentId, { pageSize: 50 }, { signal });
    },
    enabled: Boolean(agentId && tenantId),
  });
}

export function useExecuteAgentMutation() {
  const api = useApiClient();
  const queryClient = useQueryClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;

  return useMutation({
    mutationFn: ({
      agent,
      input,
    }: {
      agent: Agent;
      input: Record<string, unknown>;
    }): Promise<ExecutionRun> => {
      if (!tenantId) {
        throw new Error("A tenant must be selected before executing an Agent.");
      }
      return api.executeAgent(agent.id, input);
    },
    onSuccess: (run) => {
      if (!tenantId) {
        return;
      }
      void queryClient.invalidateQueries({
        queryKey: queryKeys.agentRuns(tenantId, run.agent_id),
      });
    },
  });
}

export function useAgentEventsQuery(agentId: string | undefined) {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useQuery<AgentEventListData>({
    queryKey: queryKeys.agentEvents(tenantId ?? "no-tenant", agentId ?? "unknown"),
    queryFn: ({ signal }) => {
      if (!agentId) {
        throw new Error("An agent identifier is required");
      }
      return api.listAgentEvents(agentId, { pageSize: 50 }, { signal });
    },
    enabled: Boolean(agentId && tenantId),
  });
}

export function useUpdateAgentMutation() {
  const api = useApiClient();
  const queryClient = useQueryClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;

  return useMutation({
    mutationFn: ({ agent, input }: { agent: Agent; input: AgentUpdateInput }) => {
      if (!tenantId) {
        throw new Error("A tenant must be selected before editing an Agent.");
      }
      return api.updateAgent(agent.id, agent.revision, input);
    },
    onSuccess: (agent) => {
      if (!tenantId) {
        return;
      }
      syncAgentCaches(queryClient, tenantId, agent);
    },
  });
}

export function useArchiveAgentMutation() {
  const api = useApiClient();
  const queryClient = useQueryClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;

  return useMutation({
    mutationFn: ({ agent, reason }: { agent: Agent; reason: string }) => {
      if (!tenantId) {
        throw new Error("A tenant must be selected before archiving an Agent.");
      }
      return api.archiveAgent(agent.id, agent.revision, reason);
    },
    onSuccess: (agent) => {
      if (!tenantId) {
        return;
      }
      syncAgentCaches(queryClient, tenantId, agent);
    },
  });
}

export function useRestoreAgentMutation() {
  const api = useApiClient();
  const queryClient = useQueryClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;

  return useMutation({
    mutationFn: ({ agent, reason }: { agent: Agent; reason: string }) => {
      if (!tenantId) {
        throw new Error("A tenant must be selected before restoring an Agent.");
      }
      return api.restoreAgent(agent.id, agent.revision, reason);
    },
    onSuccess: (agent) => {
      if (!tenantId) {
        return;
      }
      syncAgentCaches(queryClient, tenantId, agent);
    },
  });
}

export type { AgentStatus };
