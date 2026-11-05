import { ScrollText } from "lucide-react";

import { PlannedModulePage } from "../components/planned-module-page";
import { useDocumentTitle } from "../hooks/use-document-title";

export function AuditPage() {
  useDocumentTitle("Audit");
  return (
    <PlannedModulePage
      eyebrow="Operations"
      title="Audit"
      description="Explore immutable governance evidence across identity, policy, approvals, and execution. The audit evidence chain is deferred beyond Phase 1-A."
      icon={ScrollText}
      phase="Phase 1-C"
      summary="No audit events, chain verification, or evidence exports exist in this release. The API emits correlation IDs for future traceability, but these are not an audit log."
      capabilities={[
        {
          title: "Append-only event capture",
          description: "Persist governance-relevant events with actor, tenant, and action context.",
        },
        {
          title: "Evidence chain verification",
          description: "Detect tampering through integrity checks over ordered records.",
        },
        {
          title: "Controlled export",
          description: "Produce tenant-scoped evidence packages for internal or external review.",
        },
        {
          title: "Retention policy",
          description: "Apply configurable retention and legal-hold behavior.",
        },
      ]}
    />
  );
}
