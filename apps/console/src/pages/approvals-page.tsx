import { ClipboardCheck } from "lucide-react";

import { PlannedModulePage } from "../components/planned-module-page";
import { useDocumentTitle } from "../hooks/use-document-title";

export function ApprovalsPage() {
  useDocumentTitle("Approvals");
  return (
    <PlannedModulePage
      eyebrow="Operations"
      title="Approvals"
      description="Review and decide the human checkpoints that gate high-impact agent actions. The approval engine is deferred beyond Phase 1-A."
      icon={ClipboardCheck}
      phase="Phase 1-B"
      summary="No approval requests, queues, decisions, or escalation paths exist in this release. The Registry does not yet invoke an approval flow."
      capabilities={[
        {
          title: "Approval request generation",
          description: "Create reviewable requests from policy and risk conditions.",
        },
        {
          title: "Human review queue",
          description: "Assign, claim, and resolve requests with clear audit context.",
        },
        {
          title: "Decision evidence",
          description: "Record reviewer, rationale, timestamp, and resulting state.",
        },
        {
          title: "Policy-aware routing",
          description: "Route requests to the correct tenant, owner, and escalation tier.",
        },
      ]}
    />
  );
}
