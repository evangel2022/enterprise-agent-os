import type { z } from "zod";

import {
  agentDetailEnvelopeSchema,
  agentEventListEnvelopeSchema,
  agentListEnvelopeSchema,
  errorEnvelopeSchema,
  executionRunEnvelopeSchema,
  executionRunListEnvelopeSchema,
  livenessEnvelopeSchema,
  operationsSummaryEnvelopeSchema,
  readinessEnvelopeSchema,
  readinessErrorDetailsSchema,
  tenantDiscoveryEnvelopeSchema,
  type Agent,
  type AgentEventListData,
  type AgentListData,
  type AgentStatus,
  type AgentType,
  type ExecutionRun,
  type ExecutionRunListData,
  type ExecutionStatus,
  type LivenessData,
  type OperationsSummary,
  type OperationsSummaryWindow,
  type ReadinessData,
  type TenantDiscoveryData,
  type RiskLevel,
} from "./schemas";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly requestId: string | undefined;

  constructor(
    status: number,
    code: string,
    message: string,
    details?: unknown,
    requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

export interface ApiClientOptions {
  baseUrl: string;
  fetchImpl?: typeof fetch;
}

export interface RequestOptions {
  signal?: AbortSignal;
}

export interface ExecutionRequestOptions extends RequestOptions {
  idempotencyKey?: string | undefined;
}

export interface AgentQuery {
  status?: AgentStatus | undefined;
  risk?: RiskLevel | undefined;
  agentType?: AgentType | undefined;
  cursor?: string | undefined;
  pageSize?: number | undefined;
}

export interface ApiClient {
  getLiveness(options?: RequestOptions): Promise<LivenessData>;
  getReadiness(options?: RequestOptions): Promise<ReadinessData>;
  getMyTenants(options?: RequestOptions): Promise<TenantDiscoveryData>;
  listAgents(query?: AgentQuery, options?: RequestOptions): Promise<AgentListData>;
  getAgent(agentId: string, options?: RequestOptions): Promise<Agent>;
  createAgent(input: AgentCreateInput, options?: RequestOptions): Promise<Agent>;
  updateAgent(
    agentId: string,
    expectedRevision: number,
    input: AgentUpdateInput,
    options?: RequestOptions,
  ): Promise<Agent>;
  activateAgent(
    agentId: string,
    expectedRevision: number,
    options?: RequestOptions,
  ): Promise<Agent>;
  disableAgent(agentId: string, expectedRevision: number, options?: RequestOptions): Promise<Agent>;
  archiveAgent(
    agentId: string,
    expectedRevision: number,
    reason: string,
    options?: RequestOptions,
  ): Promise<Agent>;
  restoreAgent(
    agentId: string,
    expectedRevision: number,
    reason: string,
    options?: RequestOptions,
  ): Promise<Agent>;
  listAgentEvents(
    agentId: string,
    query?: AgentEventQuery,
    options?: RequestOptions,
  ): Promise<AgentEventListData>;
  executeAgent(
    agentId: string,
    input: Record<string, unknown>,
    options?: ExecutionRequestOptions,
  ): Promise<ExecutionRun>;
  listAgentRuns(
    agentId: string,
    query?: AgentRunQuery,
    options?: RequestOptions,
  ): Promise<ExecutionRunListData>;
  listRuns(query?: RunQuery, options?: RequestOptions): Promise<ExecutionRunListData>;
  getRun(runId: string, options?: RequestOptions): Promise<ExecutionRun>;
  getOperationsSummary(
    window: OperationsSummaryWindow,
    options?: RequestOptions,
  ): Promise<OperationsSummary>;
}

interface InternalRequestOptions extends RequestOptions {
  query?: Record<string, string | undefined>;
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
  headers?: HeadersInit;
}

export interface AgentCreateInput {
  slug: string;
  name: string;
  description: string;
  agent_type: AgentType;
  risk_level: RiskLevel;
  config: Record<string, unknown>;
}

export interface AgentUpdateInput {
  name?: string | undefined;
  description?: string | undefined;
  agent_type?: AgentType | undefined;
  risk_level?: RiskLevel | undefined;
  config?: Record<string, unknown> | undefined;
}

export interface AgentEventQuery {
  cursor?: string | undefined;
  pageSize?: number | undefined;
}

export interface AgentRunQuery {
  cursor?: string | undefined;
  pageSize?: number | undefined;
}

export interface RunQuery {
  agentId?: string | undefined;
  status?: ExecutionStatus | undefined;
  cursor?: string | undefined;
  pageSize?: number | undefined;
}

function buildUrl(
  baseUrl: string,
  path: string,
  query?: Record<string, string | undefined>,
): string {
  const url = `${baseUrl.replace(/\/+$/, "")}${path}`;
  if (!query) {
    return url;
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value.length > 0) {
      params.set(key, value);
    }
  }
  const encoded = params.toString();
  return encoded ? `${url}?${encoded}` : url;
}

function parseErrorPayload(payload: unknown, fallbackStatus: number): ApiError {
  const parsed = errorEnvelopeSchema.safeParse(payload);
  if (!parsed.success) {
    return new ApiError(
      fallbackStatus,
      "invalid_error_response",
      "The API returned an unexpected error response.",
    );
  }
  return new ApiError(
    fallbackStatus,
    parsed.data.error.code,
    parsed.data.error.message,
    parsed.data.error.details,
    parsed.data.meta.request_id,
  );
}

export function createApiClient({ baseUrl, fetchImpl }: ApiClientOptions): ApiClient {
  const requestFetch = fetchImpl ?? globalThis.fetch.bind(globalThis);

  async function request<T>(
    path: string,
    schema: z.ZodType<T>,
    options: InternalRequestOptions = {},
  ): Promise<T> {
    let response: Response;
    const headers = new Headers(options.headers);
    headers.set("Accept", "application/json");
    if (options.body !== undefined) {
      headers.set("Content-Type", "application/json");
    }

    try {
      response = await requestFetch(buildUrl(baseUrl, path, options.query), {
        method: options.method ?? "GET",
        headers,
        credentials: "same-origin",
        ...(options.body === undefined ? {} : { body: JSON.stringify(options.body) }),
        ...(options.signal ? { signal: options.signal } : {}),
      });
    } catch (error) {
      if (error instanceof ApiError) {
        throw error;
      }
      if (error instanceof DOMException && error.name === "AbortError") {
        throw error;
      }
      throw new ApiError(
        0,
        "network_error",
        "The Console could not reach the Enterprise Agent OS API.",
      );
    }

    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new ApiError(
        response.status,
        "invalid_json",
        "The API returned a response that was not valid JSON.",
      );
    }

    if (!response.ok) {
      throw parseErrorPayload(payload, response.status);
    }

    const parsed = schema.safeParse(payload);
    if (!parsed.success) {
      throw new ApiError(
        502,
        "invalid_api_response",
        "The API response did not match the published contract.",
        { issues: parsed.error.issues.map((issue) => issue.path.join(".")) },
      );
    }
    return parsed.data;
  }

  return {
    async getLiveness(options) {
      const envelope = await request("/health", livenessEnvelopeSchema, options);
      return envelope.data;
    },

    async getReadiness(options) {
      try {
        const envelope = await request("/health/ready", readinessEnvelopeSchema, options);
        return envelope.data;
      } catch (error) {
        if (error instanceof ApiError && error.status === 503) {
          const checks = readinessErrorDetailsSchema.safeParse(error.details);
          if (checks.success) {
            return checks.data;
          }
        }
        throw error;
      }
    },

    async getMyTenants(options) {
      const envelope = await request("/me/tenants", tenantDiscoveryEnvelopeSchema, options);
      return envelope.data;
    },

    async listAgents(query, options) {
      const envelope = await request("/agents", agentListEnvelopeSchema, {
        ...options,
        query: {
          status: query?.status,
          risk_level: query?.risk,
          agent_type: query?.agentType,
          cursor: query?.cursor,
          page_size: query?.pageSize === undefined ? undefined : String(query.pageSize),
        },
      });
      return envelope.data;
    },

    async getAgent(agentId, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}`,
        agentDetailEnvelopeSchema,
        options,
      );
      return envelope.data;
    },

    async createAgent(input, options) {
      const envelope = await request("/agents", agentDetailEnvelopeSchema, {
        ...options,
        method: "POST",
        body: input,
      });
      return envelope.data;
    },

    async activateAgent(agentId, expectedRevision, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}/activate`,
        agentDetailEnvelopeSchema,
        {
          ...options,
          method: "POST",
          headers: { "If-Match": `"agent-r${String(expectedRevision)}"` },
        },
      );
      return envelope.data;
    },

    async updateAgent(agentId, expectedRevision, input, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}`,
        agentDetailEnvelopeSchema,
        {
          ...options,
          method: "PATCH",
          body: input,
          headers: { "If-Match": `"agent-r${String(expectedRevision)}"` },
        },
      );
      return envelope.data;
    },

    async disableAgent(agentId, expectedRevision, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}/disable`,
        agentDetailEnvelopeSchema,
        {
          ...options,
          method: "POST",
          headers: { "If-Match": `"agent-r${String(expectedRevision)}"` },
        },
      );
      return envelope.data;
    },

    async archiveAgent(agentId, expectedRevision, reason, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}/archive`,
        agentDetailEnvelopeSchema,
        {
          ...options,
          method: "POST",
          body: { reason },
          headers: { "If-Match": `"agent-r${String(expectedRevision)}"` },
        },
      );
      return envelope.data;
    },

    async restoreAgent(agentId, expectedRevision, reason, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}/restore`,
        agentDetailEnvelopeSchema,
        {
          ...options,
          method: "POST",
          body: { reason },
          headers: { "If-Match": `"agent-r${String(expectedRevision)}"` },
        },
      );
      return envelope.data;
    },

    async listAgentEvents(agentId, query, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}/events`,
        agentEventListEnvelopeSchema,
        {
          ...options,
          query: {
            cursor: query?.cursor,
            page_size: query?.pageSize === undefined ? undefined : String(query.pageSize),
          },
        },
      );
      return envelope.data;
    },

    async executeAgent(agentId, input, options) {
      const { idempotencyKey, ...requestOptions } = options ?? {};
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}/execute`,
        executionRunEnvelopeSchema,
        {
          ...requestOptions,
          ...(idempotencyKey ? { headers: { "Idempotency-Key": idempotencyKey } } : {}),
          method: "POST",
          body: { input },
        },
      );
      return envelope.data;
    },

    async listAgentRuns(agentId, query, options) {
      const envelope = await request(
        `/agents/${encodeURIComponent(agentId)}/runs`,
        executionRunListEnvelopeSchema,
        {
          ...options,
          query: {
            cursor: query?.cursor,
            page_size: query?.pageSize === undefined ? undefined : String(query.pageSize),
          },
        },
      );
      return envelope.data;
    },

    async listRuns(query, options) {
      const envelope = await request("/runs", executionRunListEnvelopeSchema, {
        ...options,
        query: {
          agent_id: query?.agentId,
          status: query?.status,
          cursor: query?.cursor,
          page_size: query?.pageSize === undefined ? undefined : String(query.pageSize),
        },
      });
      return envelope.data;
    },

    async getRun(runId, options) {
      const envelope = await request(
        `/runs/${encodeURIComponent(runId)}`,
        executionRunEnvelopeSchema,
        options,
      );
      return envelope.data;
    },

    async getOperationsSummary(window, options) {
      const envelope = await request("/operations/summary", operationsSummaryEnvelopeSchema, {
        ...options,
        query: { window },
      });
      return envelope.data;
    },
  };
}
