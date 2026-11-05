import { Shield } from "lucide-react";

import { PlannedModulePage } from "../components/planned-module-page";
import { useDocumentTitle } from "../hooks/use-document-title";

export function PoliciesPage() {
  useDocumentTitle("Policies");
  return (
    <PlannedModulePage
      eyebrow="Workspace"
      title="Policies"
      description="Author, simulate, and bind runtime policy for agents and tools. OPA is provisioned as infrastructure only; policy management is not implemented."
      icon={Shield}
      phase="Phase 1-B"
      summary="No policies, policy versions, bindings, simulations, or decisions are exposed. The local OPA container participates in readiness checks only."
      capabilities={[
        {
          title: "Policy authoring",
          description: "Draft and review Rego policy with validation and version history.",
        },
        {
          title: "Decision simulation",
          description: "Test a proposed policy against representative request inputs.",
        },
        {
          title: "Agent and tool bindings",
          description: "Scope policy bundles to tenants, agents, and tool contracts.",
        },
        {
          title: "Controlled rollout",
          description: "Promote verified changes with a human-reviewed activation path.",
        },
      ]}
    />
  );
}
