// Types mirroring the backend schemas (backend/app/schemas/system.py).
// Source of truth: docs/openapi.json.

export type HealthState = "ok" | "degraded" | "error";

export interface ComponentHealth {
  status: HealthState;
  detail: string | null;
}

export interface TesseractHealth extends ComponentHealth {
  version: string | null;
  languages: string[];
  required_languages: string[];
  missing_languages: string[];
}

export interface HealthResponse {
  status: HealthState;
  service: string;
  version: string;
  api_version: string;
  time: string;
  components: {
    database: ComponentHealth;
    tesseract: TesseractHealth;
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
