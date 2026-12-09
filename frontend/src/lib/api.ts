import type { HealthResponse, Problem, SnapshotResponse, SystemInfo } from "@/types/api";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_DPRS_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const API_PREFIX = "/api/v1";
const TIMEOUT_MS = 5000;

/** The backend could not be reached at all (not running, wrong port, timeout). */
export class BackendUnreachableError extends Error {
  constructor(cause?: unknown) {
    super("Backend tidak terhubung");
    this.name = "BackendUnreachableError";
    this.cause = cause;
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

async function request<T>(path: string, init?: RequestInit, acceptStatuses: number[] = []): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${API_PREFIX}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...init?.headers },
      cache: "no-store",
      signal: init?.signal ?? AbortSignal.timeout(TIMEOUT_MS),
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

export const api = {
  // 503 still carries a HealthResponse body (status "error"), so accept it.
  health: (init?: RequestInit) => request<HealthResponse>("/health", init, [503]),
  systemInfo: (init?: RequestInit) => request<SystemInfo>("/system/info", init),
  createSnapshot: (format: "duckdb" | "parquet" = "duckdb") =>
    request<SnapshotResponse>("/system/snapshots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ format }),
      signal: AbortSignal.timeout(600_000),
    }),
};
