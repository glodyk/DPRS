// Pure mapping from API results to what the header and pages show. No React, no fetch:
// unit-tested in status.test.ts. An unknown state is never shown as "ok".
import type { AuditKeyCode, HealthResponse, HealthState, SystemInfo } from "@/types/api";

export type SystemSnapshot =
  | { kind: "loading" }
  | { kind: "unreachable"; reason: "timeout" | "network"; checkedAt: Date }
  | { kind: "api-error"; code: string; message: string; checkedAt: Date }
  | { kind: "ready"; health: HealthResponse; info: SystemInfo | null; checkedAt: Date };

export type IndicatorLevel = "checking" | "ok" | "degraded" | "error" | "unknown";

export interface Indicator {
  level: IndicatorLevel;
  label: string;
  /** Short facts for the popover / detail rows; empty when nothing is known. */
  details: string[];
}

const STATE_LABEL: Record<HealthState, string> = {
  ok: "Normal",
  degraded: "Terbatas",
  error: "Gagal",
};

const CHECKING: Indicator = { level: "checking", label: "Memeriksa…", details: [] };

function unknown(reason: string): Indicator {
  return { level: "unknown", label: "Tidak diketahui", details: [reason] };
}

function unreachableText(reason: "timeout" | "network"): string {
  return reason === "timeout"
    ? "Backend tidak menjawab dalam 5 detik"
    : "Backend tidak dapat dihubungi";
}

const AUDIT_KEY_TEXT: Record<AuditKeyCode, string> = {
  AUDIT_KEY_MISSING: "Kunci audit tidak ditemukan; pulihkan dari backup kunci",
  AUDIT_KEY_MISMATCH: "Kunci audit tidak cocok dengan database; pulihkan kunci yang benar",
  AUDIT_KEY_PERMISSIONS: "Akses file kunci audit terlalu longgar",
};

/** Application = the DPRS backend service as a whole (overall /health status). */
export function applicationIndicator(s: SystemSnapshot): Indicator {
  switch (s.kind) {
    case "loading":
      return CHECKING;
    case "unreachable":
      return { level: "error", label: "Tidak terhubung", details: [unreachableText(s.reason)] };
    case "api-error":
      return { level: "error", label: "Error", details: [`${s.code}: ${s.message}`] };
    case "ready": {
      const { health, info } = s;
      const details = [`Backend ${health.version} · API ${health.api_version}`];
      if (info) details.push(`Skema dokumen ${info.document_schema}`);
      const key = health.components.audit_key;
      if (key && key.status !== "ok") {
        details.push(key.code ? AUDIT_KEY_TEXT[key.code] : "Kunci audit belum siap");
      }
      return { level: health.status, label: STATE_LABEL[health.status], details };
    }
  }
}

export function databaseIndicator(s: SystemSnapshot): Indicator {
  if (s.kind === "loading") return CHECKING;
  if (s.kind !== "ready") return unknown("Status database tidak tersedia tanpa backend");
  const db = s.health.components.database;
  const engine = db.engine.toLowerCase() === "duckdb" ? "DuckDB" : db.engine;
  const details = [
    `${engine}${db.version ? ` ${db.version}` : ""}`,
    `Skema v${db.schema_version ?? "?"}`,
    `RAM maks ${db.memory_limit ?? "?"} · ${db.threads ?? "?"} thread`,
    db.writer_running ? "Writer berjalan" : "Writer tidak berjalan",
  ];
  if (db.detail) details.push(db.detail);
  return { level: db.status, label: STATE_LABEL[db.status], details };
}

export function ocrIndicator(s: SystemSnapshot): Indicator {
  if (s.kind === "loading") return CHECKING;
  if (s.kind !== "ready") return unknown("Status OCR tidak tersedia tanpa backend");
  const t = s.health.components.tesseract;
  const details: string[] = [];
  details.push(t.version ? `Tesseract ${t.version}` : "Tesseract tidak ditemukan");
  if (t.languages.length) details.push(`Bahasa: ${t.languages.join(", ")}`);
  if (t.missing_languages.length) details.push(`Bahasa belum terpasang: ${t.missing_languages.join(", ")}`);
  if (t.detail) details.push(t.detail);
  return { level: t.status, label: STATE_LABEL[t.status], details };
}
