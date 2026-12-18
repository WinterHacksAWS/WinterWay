// Calls the API. Every answer is either a ww.v1 response or a Failure.
import type { AssessRequest, AssessResponse, ContextResponse, ErrorResponse } from "./contract/ww.v1.ts";

const BASE: string = import.meta.env.VITE_API_BASE ?? "";
const TIMEOUT_MS = 20_000;

export class Failure extends Error {
  /** A contract code, or null for a network problem or an error outside the contract. */
  readonly code: ErrorResponse["code"] | null;
  readonly reference: string | null;

  constructor(message: string, body: Partial<ErrorResponse> = {}) {
    super(message);
    this.code = body.code ?? null;
    this.reference = body.correlation_id ?? null;
  }
}

async function call<T extends { schema_version: string }>(path: string, signal: AbortSignal, body?: AssessRequest): Promise<T> {
  let response: Response;
  let answer: unknown;
  try {
    response = await fetch(BASE + path, {
      signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
      ...(body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    });
    answer = await response.json();
  } catch {
    throw new Failure("WinterWay's server can't be reached. Check your connection and try again.");
  }
  if (!response.ok) {
    const error = (answer ?? {}) as Partial<ErrorResponse>;
    throw new Failure(error.message ?? "Something went wrong. Try again later.", error);
  }
  if ((answer as T | null)?.schema_version !== "ww.v1") throw new Failure("This page is out of date. Reload it.");
  return answer as T;
}

export const getContext = (signal: AbortSignal) => call<ContextResponse>("/v1/context?mode=LIVE", signal);
export const assess = (request: AssessRequest, signal: AbortSignal) => call<AssessResponse>("/v1/assess", signal, request);
