import { ApiError } from "@eaos/api-client";

export interface PresentedError {
  description: string;
  requestId: string | undefined;
}

export function presentError(error: unknown): PresentedError {
  if (error instanceof ApiError) {
    return {
      description: error.message,
      requestId: error.requestId,
    };
  }
  if (error instanceof Error) {
    return {
      description: error.message,
      requestId: undefined,
    };
  }
  return {
    description: "An unexpected error occurred while loading this view.",
    requestId: undefined,
  };
}
