import type { AgentStatus, RiskLevel, ToolCategory } from "@eaos/api-client";
import type { StatusTone } from "@eaos/ui";

interface StatusPresentation {
  label: string;
  tone: StatusTone;
}

export const agentStatusPresentation: Record<AgentStatus, StatusPresentation> = {
  active: { label: "Active", tone: "success" },
  pilot: { label: "Pilot", tone: "info" },
  review: { label: "In review", tone: "warning" },
  draft: { label: "Draft", tone: "neutral" },
};

export const riskPresentation: Record<RiskLevel, StatusPresentation> = {
  low: { label: "Low risk", tone: "neutral" },
  medium: { label: "Medium risk", tone: "warning" },
  high: { label: "High risk", tone: "danger" },
};

export const toolCategoryLabel: Record<ToolCategory, string> = {
  knowledge: "Knowledge",
  data: "Data",
  communication: "Communication",
  productivity: "Productivity",
  security: "Security",
  finance: "Finance",
};

export const chartColors: Record<AgentStatus, string> = {
  active: "#34a853",
  pilot: "#0071e3",
  review: "#c47f17",
  draft: "#a1a1a6",
};
