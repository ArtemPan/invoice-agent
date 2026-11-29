import createClient from "openapi-fetch";

import type { paths } from "./schema";

const baseUrl = typeof window === "undefined" ? "/api" : `${window.location.origin}/api`;

export const api = createClient<paths>({ baseUrl, fetch: (request) => globalThis.fetch(request) });

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

type ErrorBody = { error?: { code?: string; message?: string } };

const FALLBACK_MESSAGE = "Something went wrong. Please try again.";

export function toApiError(status: number, body: unknown): ApiError {
  const details = (body as ErrorBody | undefined)?.error;
  return new ApiError(status, details?.code ?? "unexpected", details?.message ?? FALLBACK_MESSAGE);
}

export async function unwrap<T>(request: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  const { data, error, response } = await request;
  if (!response.ok) {
    throw toApiError(response.status, error);
  }
  return data as T;
}

export function isSignedOut(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}
