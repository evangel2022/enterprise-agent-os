import { z } from "zod";

export const responseMetaSchema = z.object({
  request_id: z.string().min(1),
  timestamp: z.string().min(1),
});

const errorInfoSchema = z.object({
  code: z.string().min(1),
  message: z.string().min(1),
  details: z.record(z.string(), z.unknown()).nullable().optional(),
});

export const errorEnvelopeSchema = z.object({
  error: errorInfoSchema,
  meta: responseMetaSchema,
});

export const livenessDataSchema = z.object({
  status: z.literal("ok"),
  service: z.string().min(1),
  version: z.string().min(1),
  environment: z.string().min(1),
  timestamp: z.string().min(1),
});

export const livenessEnvelopeSchema = z.object({
  data: livenessDataSchema,
  meta: responseMetaSchema,
});

export const dependencyCheckSchema = z.object({
  name: z.string().min(1),
  status: z.enum(["up", "down"]),
  latency_ms: z.number().nonnegative(),
  detail: z.string(),
});

export const readinessDataSchema = z.object({
  status: z.enum(["ready", "not_ready"]),
  checks: z.array(dependencyCheckSchema),
  checked_at: z.string().min(1),
});

export const readinessEnvelopeSchema = z.object({
  data: readinessDataSchema,
  meta: responseMetaSchema,
});

export const readinessErrorDetailsSchema = z.object({
  status: z.enum(["ready", "not_ready"]),
  checks: z.array(dependencyCheckSchema),
  checked_at: z.string().min(1),
});

export const tenantMembershipSummarySchema = z.object({
  tenant_id: z.uuid(),
  tenant_slug: z.string().min(1),
  tenant_name: z.string().min(1),
  role: z.enum(["owner", "admin", "operator", "auditor", "viewer"]),
});

export const tenantDiscoveryDataSchema = z.object({
  items: z.array(tenantMembershipSummarySchema),
});

export const tenantDiscoveryEnvelopeSchema = z.object({
  data: tenantDiscoveryDataSchema,
  meta: responseMetaSchema,
});

export const agentStatusSchema = z.enum(["draft", "active", "disabled", "archived"]);
export const agentTypeSchema = z.enum(["assistant", "workflow", "integration"]);
export const riskLevelSchema = z.enum(["low", "medium", "high"]);

export const agentSchema = z.object({
  id: z.uuid(),
  slug: z.string().min(1),
  name: z.string().min(1),
  description: z.string(),
  agent_type: agentTypeSchema,
  status: agentStatusSchema,
  risk_level: riskLevelSchema,
  config: z.record(z.string(), z.unknown()),
  revision: z.number().int().nonnegative(),
  created_by: z.uuid(),
  updated_by: z.uuid(),
  created_at: z.string().min(1),
  updated_at: z.string().min(1),
  archived_at: z.string().nullable(),
  archived_by: z.uuid().nullable(),
});

export const agentListDataSchema = z.object({
  items: z.array(agentSchema),
  next_cursor: z.string().nullable(),
  has_more: z.boolean(),
});

export const agentListEnvelopeSchema = z.object({
  data: agentListDataSchema,
  meta: responseMetaSchema,
});

export const agentDetailEnvelopeSchema = z.object({
  data: agentSchema,
  meta: responseMetaSchema,
});

export const agentEventActionSchema = z.enum([
  "created",
  "updated",
  "activated",
  "disabled",
  "archived",
  "restored",
]);

export const agentEventSchema = z.object({
  id: z.uuid(),
  agent_id: z.uuid(),
  actor_user_id: z.uuid(),
  action: agentEventActionSchema,
  from_status: agentStatusSchema.nullable(),
  to_status: agentStatusSchema.nullable(),
  reason: z.string().nullable(),
  revision: z.number().int().nonnegative(),
  request_id: z.string().min(1),
  occurred_at: z.string().min(1),
  metadata: z.record(z.string(), z.unknown()),
});

export const agentEventListDataSchema = z.object({
  items: z.array(agentEventSchema),
  next_cursor: z.string().nullable(),
  has_more: z.boolean(),
});

export const agentEventListEnvelopeSchema = z.object({
  data: agentEventListDataSchema,
  meta: responseMetaSchema,
});

export const executionStatusSchema = z.enum(["queued", "running", "succeeded", "failed"]);
export const executionRunErrorSchema = z.object({
  code: z.string().min(1),
  message: z.string().min(1),
});
export const executionRunSchema = z.object({
  id: z.uuid(),
  tenant_id: z.uuid(),
  agent_id: z.uuid(),
  agent_revision: z.number().int().nonnegative(),
  actor_user_id: z.uuid(),
  request_id: z.string().min(1),
  trace_id: z.uuid(),
  status: executionStatusSchema,
  input: z.record(z.string(), z.unknown()),
  output: z.record(z.string(), z.unknown()).nullable(),
  error: executionRunErrorSchema.nullable(),
  provider: z.string().nullable().optional(),
  model: z.string().nullable().optional(),
  provider_request_id: z.string().nullable().optional(),
  prompt_tokens: z.number().int().nonnegative().nullable().optional(),
  completion_tokens: z.number().int().nonnegative().nullable().optional(),
  total_tokens: z.number().int().nonnegative().nullable().optional(),
  latency_ms: z.number().int().nonnegative().nullable().optional(),
  created_at: z.string().min(1),
  started_at: z.string().nullable(),
  completed_at: z.string().nullable(),
});
export const executionRunEnvelopeSchema = z.object({
  data: executionRunSchema,
  meta: responseMetaSchema,
});
export const executionRunListDataSchema = z.object({
  items: z.array(executionRunSchema),
  next_cursor: z.string().nullable(),
  has_more: z.boolean(),
});
export const executionRunListEnvelopeSchema = z.object({
  data: executionRunListDataSchema,
  meta: responseMetaSchema,
});

export const operationsSummaryWindowSchema = z.enum(["7d", "30d"]);
export const operationsAgentSummarySchema = z.object({
  draft: z.number().int().nonnegative(),
  active: z.number().int().nonnegative(),
  disabled: z.number().int().nonnegative(),
  archived: z.number().int().nonnegative(),
  total: z.number().int().nonnegative(),
});
export const operationsRunSummarySchema = z.object({
  total: z.number().int().nonnegative(),
  queued: z.number().int().nonnegative(),
  running: z.number().int().nonnegative(),
  succeeded: z.number().int().nonnegative(),
  failed: z.number().int().nonnegative(),
  unknown_outcome: z.number().int().nonnegative(),
  before_dispatch_interrupted: z.number().int().nonnegative(),
  other_failed: z.number().int().nonnegative(),
  terminal_total: z.number().int().nonnegative(),
  success_rate: z.number().min(0).max(1).nullable(),
  failure_rate: z.number().min(0).max(1).nullable(),
  rate_denominator: z.string().min(1),
});
export const operationsTrendBucketSchema = z.object({
  date: z.string().min(1),
  total: z.number().int().nonnegative(),
  succeeded: z.number().int().nonnegative(),
  failed: z.number().int().nonnegative(),
  unknown_outcome: z.number().int().nonnegative(),
  before_dispatch_interrupted: z.number().int().nonnegative(),
});
export const operationsSummarySchema = z.object({
  generated_at: z.string().min(1),
  window: operationsSummaryWindowSchema,
  window_start: z.string().min(1),
  window_end: z.string().min(1),
  agents: operationsAgentSummarySchema,
  runs: operationsRunSummarySchema,
  trend: z.array(operationsTrendBucketSchema),
});
export const operationsSummaryEnvelopeSchema = z.object({
  data: operationsSummarySchema,
  meta: responseMetaSchema,
});

export type Agent = z.infer<typeof agentSchema>;
export type AgentStatus = z.infer<typeof agentStatusSchema>;
export type AgentType = z.infer<typeof agentTypeSchema>;
export type RiskLevel = z.infer<typeof riskLevelSchema>;
export type AgentListData = z.infer<typeof agentListDataSchema>;
export type AgentEvent = z.infer<typeof agentEventSchema>;
export type AgentEventAction = z.infer<typeof agentEventActionSchema>;
export type AgentEventListData = z.infer<typeof agentEventListDataSchema>;
export type ExecutionStatus = z.infer<typeof executionStatusSchema>;
export type ExecutionRun = z.infer<typeof executionRunSchema>;
export type ExecutionRunError = z.infer<typeof executionRunErrorSchema>;
export type ExecutionRunListData = z.infer<typeof executionRunListDataSchema>;
export type OperationsAgentSummary = z.infer<typeof operationsAgentSummarySchema>;
export type OperationsRunSummary = z.infer<typeof operationsRunSummarySchema>;
export type OperationsSummary = z.infer<typeof operationsSummarySchema>;
export type OperationsSummaryWindow = z.infer<typeof operationsSummaryWindowSchema>;
export type OperationsTrendBucket = z.infer<typeof operationsTrendBucketSchema>;
export type DependencyCheck = z.infer<typeof dependencyCheckSchema>;
export type ReadinessData = z.infer<typeof readinessDataSchema>;
export type LivenessData = z.infer<typeof livenessDataSchema>;
export type TenantMembershipSummary = z.infer<typeof tenantMembershipSummarySchema>;
export type TenantDiscoveryData = z.infer<typeof tenantDiscoveryDataSchema>;
export type ResponseMeta = z.infer<typeof responseMetaSchema>;
