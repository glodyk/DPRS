// Central HTTP client for the DPRS backend (/api/v1). Every endpoint module uses request().
import type { Problem } from "@/types/api";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_DPRS_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export const API_PREFIX = "/api/v1";
export const DEFAULT_TIMEOUT_MS = 5000;

/** The backend could not be reached at all (not running, wrong port, timeout). */
export class BackendUnreachableError extends Error {
  /** "timeout": no answer within the time limit; "network": connection refused/failed. */
  readonly reason: "timeout" | "network";
  constructor(cause?: unknown) {
    super("Backend tidak terhubung");
    this.name = "BackendUnreachableError";
    this.cause = cause;
    this.reason =
      cause instanceof DOMException && (cause.name === "TimeoutError" || cause.name === "AbortError")
        ? "timeout"
        : "network";
  }
}

/** The backend answered with an RFC 9457 problem response. */
export class ApiError extends Error {
  readonly problem: Problem;
  constructor(problem: Problem) {
    super(problem.detail ?? problem.title);
    this.name = "ApiError";
    this.problem = problem;
  }
}

export async function request<T>(
  path: string,
  init?: RequestInit,
  acceptStatuses: number[] = [],
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${API_PREFIX}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...init?.headers },
      cache: "no-store",
      signal: init?.signal ?? AbortSignal.timeout(DEFAULT_TIMEOUT_MS),
    });
  } catch (error) {
    throw new BackendUnreachableError(error);
  }

  if (!response.ok && !acceptStatuses.includes(response.status)) {
    const body: unknown = await response.json().catch(() => null);
    if (body && typeof body === "object" && "code" in body && "title" in body) {
      throw new ApiError(body as Problem);
    }
    throw new ApiError({
      type: "about:blank",
      title: response.statusText || "Request failed",
      status: response.status,
      code: `HTTP_${response.status}`,
    });
  }
  return (await response.json()) as T;
}
