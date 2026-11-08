import type { Agent, AgentListData } from "@eaos/api-client";

export const fixtureAgents: Agent[] = [
  {
    id: "11111111-1111-4111-8111-111111111111",
    slug: "customer-support-triage",
    name: "Customer Support Triage",
    description: "Classifies inbound support requests and drafts a routing recommendation.",
    agent_type: "assistant",
    status: "active",
    risk_level: "medium",
    config: { model: "support-triage-v1" },
    revision: 3,
    created_by: "33333333-3333-4333-8333-333333333333",
    updated_by: "33333333-3333-4333-8333-333333333333",
    created_at: "2026-09-12T09:30:00Z",
    updated_at: "2026-10-24T15:10:00Z",
    archived_at: null,
    archived_by: null,
  },
  {
    id: "22222222-2222-4222-8222-222222222222",
    slug: "invoice-reconciliation",
    name: "Invoice Reconciliation",
    description: "Compares vendor invoices with purchase orders and proposes exceptions.",
    agent_type: "workflow",
    status: "draft",
    risk_level: "high",
    config: { model: "invoice-reconciliation-v1" },
    revision: 1,
    created_by: "33333333-3333-4333-8333-333333333333",
    updated_by: "33333333-3333-4333-8333-333333333333",
    created_at: "2026-10-01T13:45:00Z",
    updated_at: "2026-10-01T13:45:00Z",
    archived_at: null,
    archived_by: null,
  },
];

export const fixtureAgentList: AgentListData = {
  items: fixtureAgents,
  next_cursor: null,
  has_more: false,
};
