import { Plug } from "lucide-react";

import { PlannedModulePage } from "../components/planned-module-page";
import { useDocumentTitle } from "../hooks/use-document-title";

export function ToolsMcpPage() {
  useDocumentTitle("Tools & MCP");
  return (
    <PlannedModulePage
      eyebrow="Workspace"
      title="Tools & MCP"
      description="Discover, approve, and govern the tools enterprise agents may call. This control plane is deferred beyond Phase 1-A."
      icon={Plug}
      phase="Phase 1-B"
      summary="No MCP servers, tool catalog, credential bindings, or gateway calls exist in this release. Declared tool contracts are visible on individual seed agent records only."
      capabilities={[
        {
          title: "MCP server registry",
          description: "Register servers, review transport metadata, and track ownership.",
        },
        {
          title: "Tool discovery",
          description: "Inspect schemas and produce a reviewable capability inventory.",
        },
        {
          title: "Gateway enforcement",
          description: "Route every tool call through authorization and evidence capture.",
        },
        {
          title: "Scoped credentials",
          description: "Keep credentials server-side and scope access per tenant and tool.",
        },
      ]}
    />
  );
}
