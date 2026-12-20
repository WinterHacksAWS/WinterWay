// Calls the API. Every answer is either a ww.v1 response or a Failure.
import type {
  AlertsRequest, AlertsResponse, AreaContextRequest, AssessRequest, AssessResponse, ContextResponse, ErrorResponse, MatrixRequest, MatrixResponse, RoutesRequest, RoutesResponse,
} from "./contract/ww.v1.ts";

const BASE: string = import.meta.env.VITE_API_BASE ?? "";
const TIMEOUT_MS = 20_000;

export class Failure extends Error {
  /** A contract code, or null for a network problem or an error outside the contract. */
  readonly code: ErrorResponse["code"] | null;
  readonly reference: string | null;
  readonly title: string | null;
  /** Which input was refused, for example "origin" (E6). */
  readonly field: string | null;
  /** What could be sent instead, for example the nearest point on a main road (E6). */
  readonly allowed: unknown[] | null;

  constructor(message: string, body: Partial<ErrorResponse> = {}, title: string | null = null) {
    super(message);
    this.code = body.code ?? null;
    this.reference = body.correlation_id ?? null;
    this.title = title;
    this.field = body.field ?? null;
    this.allowed = body.allowed_values ?? null;
  }
}

type Body = AlertsRequest | AssessRequest | MatrixRequest | RoutesRequest | AreaContextRequest;

async function call<T extends { schema_version: string }>(path: string, signal: AbortSignal, body?: Body): Promise<T> {
  let response: Response;
  let answer: unknown;
  try {
    response = await fetch(BASE + path, {
      signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
      ...(body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    });
  } catch {
    throw new Failure("WinterWay's server can't be reached. Check your connection and try again.");
  }
  try { answer = await response.json(); } catch { answer = null; }
  // The gateway's own limit: its body isn't ours. Nothing is retried until the traveller asks.
  if (response.status === 429) throw new Failure("Wait a minute, then press Try again.", {}, "Too many requests");
  if (!response.ok) {
    const error = (answer ?? {}) as Partial<ErrorResponse>;
    const fallback = response.status === 404 ? "The requested service couldn't be found." :
      response.status === 405 ? "The server couldn't accept this request." :
        "The server couldn't complete the request. Try again later.";
    throw new Failure(error.code && error.message ? error.message : fallback, error);
  }
  if ((answer as T | null)?.schema_version !== "ww.v1") throw new Failure("This page is out of date. Reload it.");
  return answer as T;
}

export const getContext = (signal: AbortSignal, mode: "LIVE" | "HISTORICAL_REPLAY" = "LIVE") =>
  call<ContextResponse>(`/v1/context?mode=${mode}`, signal);
export const assess = (request: AssessRequest, signal: AbortSignal) => call<AssessResponse>("/v1/assess", signal, request);
/** One day's grid of other departures and stays (A01). */
export const matrix = (request: MatrixRequest, signal: AbortSignal) => call<MatrixResponse>("/v1/matrix", signal, request);
/** Official government alerts beside one trip (E9). */
export const alerts = (request: AlertsRequest, signal: AbortSignal) => call<AlertsResponse>("/v1/alerts", signal, request);

// E6. Both are POST, so chosen places never appear in a web address or an access log.
export const findRoutes = (origin: [number, number], destination: [number, number], signal: AbortSignal) =>
  call<RoutesResponse>("/v1/routes", signal, {
    schema_version: "ww.v1", mode: "LIVE",
    origin: { lon: origin[0], lat: origin[1] }, destination: { lon: destination[0], lat: destination[1] },
  });
export const getAreaContext = (routeKey: string, signal: AbortSignal) =>
  call<ContextResponse>("/v1/context", signal, { schema_version: "ww.v1", mode: "LIVE", route_key: routeKey });
