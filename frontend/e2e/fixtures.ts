import type { Page, Route } from "@playwright/test";

// Synthetic API answers for UI states only (no document or patient data).
export function health(overrides: { status?: string; db?: string; ocr?: string; missing?: string[] } = {}) {
  return {
    status: overrides.status ?? "ok",
    service: "dprs",
    version: "0.1.0",
    api_version: "v1",
    time: "2026-12-10T04:00:00Z",
    components: {
      database: {
        status: overrides.db ?? "ok",
        detail: overrides.db === "error" ? "database is locked" : null,
        engine: "duckdb",
        version: "2.0.1",
        schema_version: 1,
        memory_limit: "953.6 MiB",
        threads: 2,
        writer_running: overrides.db !== "error",
      },
      tesseract: {
        status: overrides.ocr ?? "ok",
        detail: null,
        version: "5.3.4",
        languages: ["eng", "ind"],
        required_languages: ["ind", "eng"],
        missing_languages: overrides.missing ?? [],
      },
      audit_key: { status: "ok", detail: null, code: null, active_version: 1 },
    },
  };
}

export const INFO = {
  service: "dprs",
  version: "0.1.0",
  api_version: "v1",
  document_schema: "dprs.document/1",
  instance_id: "01a25b53-1111-7222-8333-444455556666",
  capabilities: ["health", "system_info", "snapshots"],
};

const json = (route: Route, body: unknown, status = 200) =>
  route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });

/** Mock the backend; `mode` selects the state. Any other API call fails the test. */
export async function mockBackend(page: Page, mode: "ok" | "degraded" | "db-error" | "down") {
  const unexpected: string[] = [];
  await page.route("http://127.0.0.1:8000/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (mode === "down") return route.abort("connectionrefused");
    if (path === "/api/v1/health") {
      if (mode === "degraded") return json(route, health({ status: "degraded", ocr: "degraded", missing: ["ind"] }));
      if (mode === "db-error") return json(route, health({ status: "error", db: "error" }), 503);
      return json(route, health());
    }
    if (path === "/api/v1/system/info") return json(route, INFO);
    unexpected.push(`${route.request().method()} ${path}`);
    return route.abort();
  });
  return unexpected;
}
