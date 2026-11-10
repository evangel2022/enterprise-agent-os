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
  AgentType,
  AgentUpdateInput,
  ExecutionRun,
  ExecutionRunListData,
  ExecutionStatus,
  OperationsSummary,
  OperationsSummaryWindow,
  ReadinessData,
  RiskLevel,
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
  runs: ["runs"] as const,
  runsForTenant: (
    tenantId: string,
    filters: {
      agentId?: string | undefined;
      status?: ExecutionStatus | undefined;
      cursor?: string | null | undefined;
    },
  ) =>
    [
      ...queryKeys.runs,
      tenantId,
      filters.agentId ?? "all-agents",
      filters.status ?? "all-statuses",
      filters.cursor ?? "first",
    ] as const,
  run: ["run"] as const,
  runForTenant: (tenantId: string, runId: string) =>
    [...queryKeys.run, tenantId, runId] as const,
  recentRuns: (tenantId: string) => ["runs", "recent", tenantId] as const,
  operations: ["operations"] as const,
  operationsSummary: (tenantId: string, window: OperationsSummaryWindow) =>
    [...queryKeys.operations, "summary", tenantId, window] as const,
  unknownOutcomeCheck: (tenantId: string, agentId: string) =>
    ["agents", agentId, "unknown-outcome-check", tenantId] as const,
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

export interface AgentListFilters {
  status?: AgentStatus | undefined;
  risk?: RiskLevel | undefined;
  agentType?: AgentType | undefined;
}

export function useAgentsQuery(filters: AgentListFilters = {}) {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  const filterKey = [
    filters.status ?? "all",
    filters.risk ?? "all",
    filters.agentType ?? "all",
  ] as const;
  const hasFilters = filterKey.some((value) => value !== "all");
  const baseKey = queryKeys.agentsForTenant(tenantId ?? "no-tenant");
  return useInfiniteQuery({
    queryKey: hasFilters ? ([...baseKey, ...filterKey] as const) : baseKey,
    queryFn: ({ pageParam, signal }) =>
      api.listAgents(
        {
          status: filters.status,
          risk: filters.risk,
          agentType: filters.agentType,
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
      idempotencyKey,
    }: {
      agent: Agent;
      input: Record<string, unknown>;
      idempotencyKey: string;
    }): Promise<ExecutionRun> => {
      if (!tenantId) {
        throw new Error("A tenant must be selected before executing an Agent.");
      }
      return api.executeAgent(agent.id, input, { idempotencyKey });
    },
    onSuccess: (run) => {
      if (!tenantId) {
        return;
      }
      void queryClient.invalidateQueries({
        queryKey: queryKeys.agentRuns(tenantId, run.agent_id),
      });
      void queryClient.invalidateQueries({ queryKey: [...queryKeys.runs, tenantId] });
      void queryClient.setQueryData(queryKeys.runForTenant(tenantId, run.id), run);
    },
  });
}

export interface RunsQueryFilters {
  agentId?: string | undefined;
  status?: ExecutionStatus | undefined;
  cursor?: string | null | undefined;
}

export function useRunsQuery(filters: RunsQueryFilters = {}) {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useQuery<ExecutionRunListData>({
    queryKey: queryKeys.runsForTenant(tenantId ?? "no-tenant", filters),
    queryFn: ({ signal }) =>
      api.listRuns(
        {
          agentId: filters.agentId,
          status: filters.status,
          cursor: filters.cursor ?? undefined,
          pageSize: 25,
        },
        { signal },
      ),
    enabled: Boolean(tenantId),
  });
}

export function useOperationsSummaryQuery(window: OperationsSummaryWindow) {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useQuery<OperationsSummary>({
    queryKey: queryKeys.operationsSummary(tenantId ?? "no-tenant", window),
    queryFn: ({ signal }) => api.getOperationsSummary(window, { signal }),
    enabled: Boolean(tenantId),
  });
}

export function useRecentRunsQuery() {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useQuery<ExecutionRunListData>({
    queryKey: queryKeys.recentRuns(tenantId ?? "no-tenant"),
    queryFn: ({ signal }) => api.listRuns({ pageSize: 6 }, { signal }),
    enabled: Boolean(tenantId),
  });
}

export function useRunQuery(runId: string | undefined) {
  const api = useApiClient();
  const tenantId = useTenantContext()?.tenant.tenant_id;
  return useQuery<ExecutionRun>({
    queryKey: queryKeys.runForTenant(tenantId ?? "no-tenant", runId ?? "unknown"),
    queryFn: ({ signal }) => {
      if (!runId) {
        throw new Error("A Run identifier is required");
      }
      return api.getRun(runId, { signal });
    },
    enabled: Boolean(runId && tenantId),
  });
}

export type UnknownOutcomeCheckStatus =
  | "checking"
  | "found"
  | "not_found"
  | "incomplete";

export function hasUnknownOutcomeInPages(
  pages: ReadonlyArray<ExecutionRunListData>,
): boolean {
  return pages.some((page) =>
    page.items.some(
      (run) => run.error?.code === "execution_interrupted_outcome_unknown",
    ),
  );
}

export function classifyUnknownOutcomeCheck({
  pages,
  isError,
  isPending,
  isFetching,
  hasNextPage,
}: {
  pages: ReadonlyArray<ExecutionRunListData>;
  isError: boolean;
  isPending: boolean;
  isFetching: boolean;
  hasNextPage: boolean;
}): UnknownOutcomeCheckStatus {
  if (isError) {
    return "incomplete";
  }
  if (hasUnknownOutcomeInPages(pages)) {
    return "found";
  }
  if (isPending || isFetching || hasNextPage) {
    return "checking";
  }
  if (pages.some((page) => page.has_more && !page.next_cursor)) {
    return "incomplete";
  }
  return "not_found";
}


export function useAgentEventsQuery(
  agentId: string | undefined,
  { enabled = true }: { enabled?: boolean } = {},
) {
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
    enabled: Boolean(agentId && tenantId && enabled),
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
