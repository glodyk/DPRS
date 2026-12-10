// System endpoints available since M1: GET /health, GET /system/info, POST /system/snapshots.
import type { HealthResponse, SnapshotResponse, SystemInfo } from "@/types/api";

import { request } from "./client";

export const systemApi = {
  // 503 still carries a HealthResponse body (status "error"), so accept it.
  health: (init?: RequestInit) => request<HealthResponse>("/health", init, [503]),
  info: (init?: RequestInit) => request<SystemInfo>("/system/info", init),
  createSnapshot: (format: "duckdb" | "parquet" = "duckdb") =>
    request<SnapshotResponse>("/system/snapshots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ format }),
      signal: AbortSignal.timeout(600_000),
    }),
};
