import { Badge, StatusBadge } from "@eaos/ui";

import type { AgentStatus, RiskLevel } from "@eaos/api-client";
import { agentStatusPresentation, riskPresentation } from "../../features/agents/presentation";

export function AgentStatusBadge({ status }: { status: AgentStatus }) {
  const presentation = agentStatusPresentation[status];
  return <StatusBadge label={presentation.label} tone={presentation.tone} />;
}

export function RiskBadge({ risk }: { risk: RiskLevel }) {
  const presentation = riskPresentation[risk];
  return <StatusBadge label={presentation.label} tone={presentation.tone} showDot={false} />;
}

export function SeedDataBadge() {
  return (
    <Badge variant="outline" className="normal-case tracking-normal">
      Seed data
    </Badge>
  );
}
