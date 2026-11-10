import { z } from "zod";

import type { Agent, AgentStatus, AgentType, RiskLevel } from "@eaos/api-client";

export const agentStatusOptions = ["all", "draft", "active", "disabled", "archived"] as const;
export const riskLevelOptions = ["all", "low", "medium", "high"] as const;
export const agentTypeOptions = ["all", "assistant", "workflow", "integration"] as const;

export const agentFilterSchema = z.object({
  search: z.string().trim().max(80, "Search must be 80 characters or fewer."),
  status: z.enum(agentStatusOptions),
  risk: z.enum(riskLevelOptions),
  agentType: z.enum(agentTypeOptions),
});

export type AgentFilterValues = z.infer<typeof agentFilterSchema>;

export const emptyAgentFilters: AgentFilterValues = {
  search: "",
  status: "all",
  risk: "all",
  agentType: "all",
};

function includesOption<T extends string>(
  values: readonly T[],
  candidate: string | null,
): candidate is T {
  return candidate !== null && (values as readonly string[]).includes(candidate);
}

export function readAgentFilters(searchParams: URLSearchParams): AgentFilterValues {
  const status = searchParams.get("status");
  const risk = searchParams.get("risk");
  const agentType = searchParams.get("type");
  return {
    search: searchParams.get("q")?.slice(0, 80) ?? "",
    status: includesOption(agentStatusOptions, status) ? status : "all",
    risk: includesOption(riskLevelOptions, risk) ? risk : "all",
    agentType: includesOption(agentTypeOptions, agentType) ? agentType : "all",
  };
}

export function writeAgentFilters(filters: AgentFilterValues): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.search.trim()) {
    params.set("q", filters.search.trim());
  }
  if (filters.status !== "all") {
    params.set("status", filters.status);
  }
  if (filters.risk !== "all") {
    params.set("risk", filters.risk);
  }
  if (filters.agentType !== "all") {
    params.set("type", filters.agentType);
  }
  return params;
}

export function filterAgentsBySearch(
  agents: readonly Agent[],
  search: string,
): Agent[] {
  const query = search.trim().toLocaleLowerCase();
  if (!query) {
    return [...agents];
  }
  return agents.filter((agent) => {
    const searchable = [agent.name, agent.slug, agent.description, agent.agent_type]
      .join(" ")
      .toLocaleLowerCase();
    return searchable.includes(query);
  });
}

/** Pure filter helper retained for unit coverage of status/risk/type semantics. */
export function filterAgents(agents: readonly Agent[], filters: AgentFilterValues): Agent[] {
  return filterAgentsBySearch(
    agents.filter((agent) => {
      if (filters.status !== "all" && agent.status !== filters.status) {
        return false;
      }
      if (filters.risk !== "all" && agent.risk_level !== filters.risk) {
        return false;
      }
      if (filters.agentType !== "all" && agent.agent_type !== filters.agentType) {
        return false;
      }
      return true;
    }),
    filters.search,
  );
}

export const statusOrder: readonly AgentStatus[] = ["active", "draft", "disabled", "archived"];

export function statusCounts(agents: readonly Agent[]): Record<AgentStatus, number> {
  return statusOrder.reduce<Record<AgentStatus, number>>(
    (counts, status) => {
      counts[status] = agents.filter((agent) => agent.status === status).length;
      return counts;
    },
    { active: 0, draft: 0, disabled: 0, archived: 0 },
  );
}

export const uniqueRisks: readonly RiskLevel[] = ["low", "medium", "high"];
export const agentTypes: readonly AgentType[] = ["assistant", "workflow", "integration"];
