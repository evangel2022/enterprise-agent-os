import { z } from "zod";

import type { Agent, AgentStatus, RiskLevel } from "@eaos/api-client";

export const agentStatusOptions = ["all", "draft", "active", "disabled", "archived"] as const;
export const riskLevelOptions = ["all", "low", "medium", "high"] as const;

export const agentFilterSchema = z.object({
  search: z.string().trim().max(80, "Search must be 80 characters or fewer."),
  status: z.enum(agentStatusOptions),
  risk: z.enum(riskLevelOptions),
});

export type AgentFilterValues = z.infer<typeof agentFilterSchema>;

export const emptyAgentFilters: AgentFilterValues = {
  search: "",
  status: "all",
  risk: "all",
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
  return {
    search: searchParams.get("q")?.slice(0, 80) ?? "",
    status: includesOption(agentStatusOptions, status) ? status : "all",
    risk: includesOption(riskLevelOptions, risk) ? risk : "all",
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
  return params;
}

export function filterAgents(agents: readonly Agent[], filters: AgentFilterValues): Agent[] {
  const query = filters.search.trim().toLocaleLowerCase();
  return agents.filter((agent) => {
    if (filters.status !== "all" && agent.status !== filters.status) {
      return false;
    }
    if (filters.risk !== "all" && agent.risk_level !== filters.risk) {
      return false;
    }
    if (!query) {
      return true;
    }
    const searchable = [agent.name, agent.slug, agent.description, agent.agent_type]
      .join(" ")
      .toLocaleLowerCase();
    return searchable.includes(query);
  });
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
