import type { AgentStatus, AgentType, RiskLevel } from "@eaos/api-client";
import type { StatusTone } from "@eaos/ui";

interface StatusPresentation {
  label: string;
  tone: StatusTone;
}

export const agentStatusPresentation: Record<AgentStatus, StatusPresentation> = {
  active: { label: "Active", tone: "success" },
  disabled: { label: "Disabled", tone: "warning" },
  draft: { label: "Draft", tone: "neutral" },
  archived: { label: "Archived", tone: "neutral" },
};

export const riskPresentation: Record<RiskLevel, StatusPresentation> = {
  low: { label: "Low risk", tone: "neutral" },
  medium: { label: "Medium risk", tone: "warning" },
  high: { label: "High risk", tone: "danger" },
};

export const agentTypeLabel: Record<AgentType, string> = {
  assistant: "Assistant",
  workflow: "Workflow",
  integration: "Integration",
};

export const chartColors: Record<AgentStatus, string> = {
  active: "#34a853",
  disabled: "#c47f17",
  draft: "#a1a1a6",
  archived: "#6e6e73",
};
