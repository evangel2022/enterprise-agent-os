import type { Agent, AgentListData } from "@eaos/api-client";

export const fixtureAgents: Agent[] = [
  {
    id: "customer-support-triage",
    name: "Customer Support Triage",
    summary: "Classifies inbound support requests and drafts a routing recommendation.",
    status: "active",
    risk_level: "medium",
    owner: "Customer Experience",
    version: "1.4.2",
    tags: ["support", "triage"],
    declared_tools: [
      {
        name: "help-center.search",
        category: "knowledge",
        description: "Search internal help-center articles and return cited excerpts.",
      },
      {
        name: "tickets.escalate",
        category: "communication",
        description: "Route a ticket to a specialist queue with a reason.",
      },
    ],
    registered_at: "2026-09-12T09:30:00Z",
    last_reviewed_at: "2026-10-24T15:10:00Z",
    source: "seed",
    read_only: true,
  },
  {
    id: "invoice-reconciliation",
    name: "Invoice Reconciliation",
    summary: "Compares vendor invoices with purchase orders and proposes exceptions.",
    status: "pilot",
    risk_level: "high",
    owner: "Finance Operations",
    version: "0.8.0",
    tags: ["finance", "reconciliation"],
    declared_tools: [
      {
        name: "erp.invoice.read",
        category: "finance",
        description: "Read invoice lines and payment status from the ERP.",
      },
    ],
    registered_at: "2026-10-01T13:45:00Z",
    last_reviewed_at: null,
    source: "seed",
    read_only: true,
  },
];

export const fixtureAgentList: AgentListData = {
  items: fixtureAgents,
  total: fixtureAgents.length,
  registry_total: fixtureAgents.length,
  source: "seed",
  notice:
    "Read-only Phase 1-A seed inventory. No live agent registry, runtime execution, policy binding, or lifecycle writes are implemented.",
};
