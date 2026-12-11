import { describe, expect, it } from "vitest";

import type { HealthResponse, SystemInfo } from "@/types/api";

import {
  applicationIndicator,
  databaseIndicator,
  ocrIndicator,
  type SystemSnapshot,
} from "./status";

const checkedAt = new Date("2026-12-10T04:00:00Z");

function health(overrides: Partial<{ overall: HealthResponse["status"]; db: HealthResponse["status"]; ocr: HealthResponse["status"]; missing: string[] }> = {}): HealthResponse {
  return {
    status: overrides.overall ?? "ok",
    service: "dprs",
    version: "0.1.0",
    api_version: "v1",
    time: "2026-12-10T04:00:00Z",
    components: {
      database: {
        status: overrides.db ?? "ok",
        detail: null,
        engine: "duckdb",
        version: "2.0.1",
        schema_version: 1,
        memory_limit: "953.6 MiB",
        threads: 2,
        writer_running: true,
      },
      tesseract: {
        status: overrides.ocr ?? "ok",
        detail: null,
        version: "5.4.0",
        languages: ["eng", "ind"],
        required_languages: ["ind", "eng"],
        missing_languages: overrides.missing ?? [],
      },
      audit_key: { status: "ok", detail: null, code: null, active_version: 1 },
    },
  };
}

const info: SystemInfo = {
  service: "dprs",
  version: "0.1.0",
  api_version: "v1",
  document_schema: "dprs.document/1",
  instance_id: "0193b7a2-0000-7000-8000-000000000000",
  capabilities: ["health", "system_info", "snapshots"],
};

const ready = (h: HealthResponse): SystemSnapshot => ({ kind: "ready", health: h, info, checkedAt });

describe("system status mapping", () => {
  it("explains a degraded audit key without showing the key", () => {
    const h = health({ overall: "degraded" });
    h.components.audit_key = {
      status: "degraded",
      detail: "Audit key file is missing",
      code: "AUDIT_KEY_MISSING",
      active_version: 1,
    };
    const ind = applicationIndicator(ready(h));
    expect(ind.level).toBe("degraded");
    expect(ind.details).toContain("Kunci audit tidak ditemukan; pulihkan dari backup kunci");
  });

  it("adds nothing when the audit key is ok or unknown (older backend)", () => {
    expect(applicationIndicator(ready(health())).details.join(" ")).not.toContain("Kunci audit");
    const old = health();
    delete old.components.audit_key;
    expect(applicationIndicator(ready(old)).level).toBe("ok");
  });

  it("shows 'checking' before the first answer", () => {
    const s: SystemSnapshot = { kind: "loading" };
    for (const f of [applicationIndicator, databaseIndicator, ocrIndicator]) {
      expect(f(s).level).toBe("checking");
    }
  });

  it("maps a healthy backend to ok everywhere", () => {
    const s = ready(health());
    expect(applicationIndicator(s)).toMatchObject({ level: "ok", label: "Normal" });
    expect(databaseIndicator(s).details).toContain("DuckDB 2.0.1");
    expect(ocrIndicator(s).details).toContain("Tesseract 5.4.0");
  });

  it("reports missing OCR languages as degraded", () => {
    const s = ready(health({ overall: "degraded", ocr: "degraded", missing: ["ind"] }));
    expect(applicationIndicator(s).level).toBe("degraded");
    expect(ocrIndicator(s)).toMatchObject({ level: "degraded", label: "Terbatas" });
    expect(ocrIndicator(s).details).toContain("Bahasa belum terpasang: ind");
    expect(databaseIndicator(s).level).toBe("ok");
  });

  it("maps a database error (HTTP 503 body) to error", () => {
    const s = ready(health({ overall: "error", db: "error" }));
    expect(applicationIndicator(s).level).toBe("error");
    expect(databaseIndicator(s)).toMatchObject({ level: "error", label: "Gagal" });
  });

  it("never shows components as ok when the backend is unreachable", () => {
    for (const reason of ["timeout", "network"] as const) {
      const s: SystemSnapshot = { kind: "unreachable", reason, checkedAt };
      expect(applicationIndicator(s)).toMatchObject({ level: "error", label: "Tidak terhubung" });
      expect(databaseIndicator(s).level).toBe("unknown");
      expect(ocrIndicator(s).level).toBe("unknown");
    }
    expect(applicationIndicator({ kind: "unreachable", reason: "timeout", checkedAt }).details[0]).toMatch(/5 detik/);
  });

  it("shows the RFC 9457 code for API errors", () => {
    const s: SystemSnapshot = { kind: "api-error", code: "INTERNAL_ERROR", message: "boom", checkedAt };
    expect(applicationIndicator(s).details).toEqual(["INTERNAL_ERROR: boom"]);
    expect(databaseIndicator(s).level).toBe("unknown");
  });
});
