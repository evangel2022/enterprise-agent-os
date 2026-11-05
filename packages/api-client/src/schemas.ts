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

export const agentStatusSchema = z.enum(["active", "pilot", "review", "draft"]);
export const riskLevelSchema = z.enum(["low", "medium", "high"]);
export const toolCategorySchema = z.enum([
  "knowledge",
  "data",
  "communication",
  "productivity",
  "security",
  "finance",
]);

export const agentToolSchema = z.object({
  name: z.string().min(1),
  category: toolCategorySchema,
  description: z.string().min(1),
});

export const agentSchema = z.object({
  id: z.string().min(1),
  name: z.string().min(1),
  summary: z.string().min(1),
  status: agentStatusSchema,
  risk_level: riskLevelSchema,
  owner: z.string().min(1),
  version: z.string().min(1),
  tags: z.array(z.string()),
  declared_tools: z.array(agentToolSchema),
  registered_at: z.string().min(1),
  last_reviewed_at: z.string().nullable(),
  source: z.literal("seed"),
  read_only: z.literal(true),
});

export const agentListDataSchema = z.object({
  items: z.array(agentSchema),
  total: z.number().int().nonnegative(),
  registry_total: z.number().int().nonnegative(),
  source: z.literal("seed"),
  notice: z.string().min(1),
});

export const agentListEnvelopeSchema = z.object({
  data: agentListDataSchema,
  meta: responseMetaSchema,
});

export const agentDetailDataSchema = z.object({
  agent: agentSchema,
  source: z.literal("seed"),
  notice: z.string().min(1),
});

export const agentDetailEnvelopeSchema = z.object({
  data: agentDetailDataSchema,
  meta: responseMetaSchema,
});

export type Agent = z.infer<typeof agentSchema>;
export type AgentStatus = z.infer<typeof agentStatusSchema>;
export type RiskLevel = z.infer<typeof riskLevelSchema>;
export type ToolCategory = z.infer<typeof toolCategorySchema>;
export type AgentTool = z.infer<typeof agentToolSchema>;
export type AgentListData = z.infer<typeof agentListDataSchema>;
export type AgentDetailData = z.infer<typeof agentDetailDataSchema>;
export type DependencyCheck = z.infer<typeof dependencyCheckSchema>;
export type ReadinessData = z.infer<typeof readinessDataSchema>;
export type LivenessData = z.infer<typeof livenessDataSchema>;
export type ResponseMeta = z.infer<typeof responseMetaSchema>;
