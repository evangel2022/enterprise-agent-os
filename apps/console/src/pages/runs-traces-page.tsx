import { Activity } from "lucide-react";

import { PlannedModulePage } from "../components/planned-module-page";
import { useDocumentTitle } from "../hooks/use-document-title";

export function RunsTracesPage() {
  useDocumentTitle("Runs & Traces");
  return (
    <PlannedModulePage
      eyebrow="Operations"
      title="Runs & Traces"
      description="Inspect agent runs, tool calls, latency, and evidence across the execution lifecycle. Execution telemetry is deferred beyond Phase 1-A."
      icon={Activity}
      phase="Phase 1-B"
      summary="There is no agent runtime, trace store, span pipeline, or execution history in this release. No counters or timelines are fabricated."
      capabilities={[
        {
          title: "Run history",
          description: "List executions with status, trigger, actor, and duration.",
        },
        {
          title: "Distributed traces",
          description: "Follow agent, tool, policy, and dependency spans end to end.",
        },
        {
          title: "Cost and latency signals",
          description: "Surface operationally useful usage and performance indicators.",
        },
        {
          title: "Failure diagnostics",
          description: "Inspect structured errors tied to correlation and trace identifiers.",
        },
      ]}
    />
  );
}
