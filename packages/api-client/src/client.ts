import type { z } from "zod";

import {
  agentDetailEnvelopeSchema,
  agentListEnvelopeSchema,
  errorEnvelopeSchema,
  livenessEnvelopeSchema,
  readinessEnvelopeSchema,
  readinessErrorDetailsSchema,
  type AgentDetailData,
  type AgentListData,
  type AgentStatus,
  type LivenessData,
  type ReadinessData,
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

export interface AgentQuery {
  status?: AgentStatus;
  risk?: RiskLevel;
  search?: string;
}

export interface ApiClient {
  getLiveness(options?: RequestOptions): Promise<LivenessData>;
  getReadiness(options?: RequestOptions): Promise<ReadinessData>;
  listAgents(query?: AgentQuery, options?: RequestOptions): Promise<AgentListData>;
  getAgent(agentId: string, options?: RequestOptions): Promise<AgentDetailData>;
}

interface InternalRequestOptions extends RequestOptions {
  query?: Record<string, string | undefined>;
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
    try {
      response = await requestFetch(buildUrl(baseUrl, path, options.query), {
        method: "GET",
        headers: { Accept: "application/json" },
        credentials: "same-origin",
        ...(options.signal ? { signal: options.signal } : {}),
      });
    } catch (error) {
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

    async listAgents(query, options) {
      const envelope = await request("/agents", agentListEnvelopeSchema, {
        ...options,
        query: {
          status: query?.status,
          risk: query?.risk,
          search: query?.search,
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
  };
}
