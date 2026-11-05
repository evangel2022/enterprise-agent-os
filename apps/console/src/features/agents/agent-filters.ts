import { z } from "zod";

import type { Agent, AgentStatus, RiskLevel } from "@eaos/api-client";

export const agentStatusOptions = ["all", "active", "pilot", "review", "draft"] as const;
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
    const searchable = [
      agent.name,
      agent.summary,
      agent.owner,
      ...agent.tags,
      ...agent.declared_tools.map((tool) => tool.name),
    ]
      .join(" ")
      .toLocaleLowerCase();
    return searchable.includes(query);
  });
}

export const statusOrder: readonly AgentStatus[] = ["active", "pilot", "review", "draft"];

export function statusCounts(agents: readonly Agent[]): Record<AgentStatus, number> {
  return statusOrder.reduce<Record<AgentStatus, number>>(
    (counts, status) => {
      counts[status] = agents.filter((agent) => agent.status === status).length;
      return counts;
    },
    { active: 0, pilot: 0, review: 0, draft: 0 },
  );
}

export function countDeclaredTools(agents: readonly Agent[]): number {
  return agents.reduce((total, agent) => total + agent.declared_tools.length, 0);
}

export const uniqueRisks: readonly RiskLevel[] = ["low", "medium", "high"];
