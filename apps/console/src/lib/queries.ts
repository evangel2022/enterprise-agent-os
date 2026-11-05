import { useQuery } from "@tanstack/react-query";
import type { AgentStatus, AgentListData, AgentDetailData, ReadinessData } from "@eaos/api-client";

import { createApiClient } from "@eaos/api-client";

import { API_BASE_URL } from "./api";

export const api = createApiClient({ baseUrl: API_BASE_URL });

export const queryKeys = {
  readiness: ["health", "readiness"] as const,
  liveness: ["health", "liveness"] as const,
  agents: ["agents", "inventory"] as const,
  agent: (agentId: string) => ["agents", agentId] as const,
};

export function useReadinessQuery() {
  return useQuery<ReadinessData>({
    queryKey: queryKeys.readiness,
    queryFn: ({ signal }) => api.getReadiness({ signal }),
    refetchInterval: 30_000,
  });
}

export function useLivenessQuery() {
  return useQuery({
    queryKey: queryKeys.liveness,
    queryFn: ({ signal }) => api.getLiveness({ signal }),
    staleTime: 60_000,
  });
}

export function useAgentsQuery() {
  return useQuery<AgentListData>({
    queryKey: queryKeys.agents,
    queryFn: ({ signal }) => api.listAgents(undefined, { signal }),
  });
}

export function useAgentQuery(agentId: string | undefined) {
  return useQuery<AgentDetailData>({
    queryKey: queryKeys.agent(agentId ?? "unknown"),
    queryFn: ({ signal }) => {
      if (!agentId) {
        throw new Error("An agent identifier is required");
      }
      return api.getAgent(agentId, { signal });
    },
    enabled: Boolean(agentId),
  });
}

export type { AgentStatus };
