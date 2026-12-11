// Types mirroring the backend schemas (backend/app/schemas/system.py).
// Source of truth: docs/openapi.json.

export type HealthState = "ok" | "degraded" | "error";

export interface ComponentHealth {
  status: HealthState;
  detail: string | null;
}

export interface DatabaseHealth extends ComponentHealth {
  engine: string;
  version: string | null;
  schema_version: number | null;
  memory_limit: string | null;
  threads: number | null;
  writer_running: boolean;
}

export interface TesseractHealth extends ComponentHealth {
  version: string | null;
  languages: string[];
  required_languages: string[];
  missing_languages: string[];
}

export type AuditKeyCode = "AUDIT_KEY_MISSING" | "AUDIT_KEY_MISMATCH" | "AUDIT_KEY_PERMISSIONS";

export interface AuditKeyHealth extends ComponentHealth {
  code: AuditKeyCode | null;
  active_version: number | null;
}

export interface HealthResponse {
  status: HealthState;
  service: string;
  version: string;
  api_version: string;
  time: string;
  components: {
    database: DatabaseHealth;
    tesseract: TesseractHealth;
    /** From schema v2 (M3.2). Optional so an older backend is still understood. */
    audit_key?: AuditKeyHealth;
  };
}

export interface SystemInfo {
  service: string;
  version: string;
  api_version: string;
  document_schema: string;
  instance_id: string;
  capabilities: string[];
}

/** RFC 9457 problem details, as returned by every DPRS API error. */
export interface Problem {
  type: string;
  title: string;
  status: number;
  code: string;
  detail?: string;
}

export interface SnapshotResponse {
  snapshot_id: string;
  format: "duckdb" | "parquet";
  location: string;
  files: string[];
}
