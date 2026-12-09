"use client";

import { useCallback, useEffect, useState } from "react";

import { API_BASE_URL, ApiError, BackendUnreachableError, api } from "@/lib/api";
import type { HealthResponse, HealthState, SystemInfo } from "@/types/api";

const POLL_INTERVAL_MS = 5000;

type State =
  | { kind: "loading" }
  | { kind: "unreachable" }
  | { kind: "error"; message: string }
  | { kind: "ready"; health: HealthResponse; info: SystemInfo };

const STATUS_STYLE: Record<HealthState, string> = {
  ok: "bg-emerald-100 text-emerald-800 ring-emerald-600/20",
  degraded: "bg-amber-100 text-amber-800 ring-amber-600/20",
  error: "bg-red-100 text-red-800 ring-red-600/20",
};

const STATUS_LABEL: Record<HealthState, string> = {
  ok: "Normal",
  degraded: "Terbatas",
  error: "Gagal",
};

function StatusBadge({ status }: { status: HealthState }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STATUS_STYLE[status]}`}
    >
      {STATUS_LABEL[status]}
    </span>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2">
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className="text-right text-sm text-slate-900">{children}</dd>
    </div>
  );
}

export function BackendStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [checkedAt, setCheckedAt] = useState<Date | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [health, info] = await Promise.all([api.health(), api.systemInfo()]);
      setState({ kind: "ready", health, info });
    } catch (error) {
      if (error instanceof BackendUnreachableError) {
        setState({ kind: "unreachable" });
      } else if (error instanceof ApiError) {
        setState({ kind: "error", message: `${error.problem.code}: ${error.message}` });
      } else {
        setState({ kind: "error", message: "Terjadi kesalahan tak terduga" });
      }
    } finally {
      setCheckedAt(new Date());
    }
  }, []);

  useEffect(() => {
    // Initial load and polling; state updates happen asynchronously after each request.
    const first = setTimeout(() => void refresh(), 0);
    const timer = setInterval(() => void refresh(), POLL_INTERVAL_MS);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [refresh]);

  return (
    <section className="w-full max-w-xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-900">Status Backend</h2>
        <button
          type="button"
          onClick={() => void refresh()}
          className="rounded-md border border-slate-300 px-3 py-1 text-sm text-slate-700 hover:bg-slate-50"
        >
          Periksa ulang
        </button>
      </div>

      {state.kind === "loading" && <p className="mt-4 text-sm text-slate-500">Memeriksa backend…</p>}

      {state.kind === "unreachable" && (
        <div role="alert" className="mt-4 rounded-lg bg-red-50 p-4 text-sm text-red-800">
          <p className="font-medium">Backend tidak terhubung</p>
          <p className="mt-1">
            Pastikan backend berjalan di <code className="font-mono">{API_BASE_URL}</code>. Lihat
            README untuk cara menjalankannya.
          </p>
        </div>
      )}

      {state.kind === "error" && (
        <div role="alert" className="mt-4 rounded-lg bg-red-50 p-4 text-sm text-red-800">
          {state.message}
        </div>
      )}

      {state.kind === "ready" && (
        <dl className="mt-4 divide-y divide-slate-100">
          <Row label="Status keseluruhan">
            <StatusBadge status={state.health.status} />
          </Row>
          <Row label="Database">
            <div className="flex flex-col items-end gap-1">
              <StatusBadge status={state.health.components.database.status} />
              <span className="text-xs text-slate-500">
                DuckDB {state.health.components.database.version ?? "-"} · skema v
                {state.health.components.database.schema_version ?? "-"} · RAM maks{" "}
                {state.health.components.database.memory_limit ?? "-"} ·{" "}
                {state.health.components.database.threads ?? "-"} thread
              </span>
            </div>
          </Row>
          <Row label="Tesseract OCR">
            <div className="flex flex-col items-end gap-1">
              <StatusBadge status={state.health.components.tesseract.status} />
              <span className="text-xs text-slate-500">
                {state.health.components.tesseract.version
                  ? `v${state.health.components.tesseract.version} · bahasa: ${state.health.components.tesseract.languages.join(", ") || "-"}`
                  : state.health.components.tesseract.detail}
              </span>
              {state.health.components.tesseract.missing_languages.length > 0 &&
                state.health.components.tesseract.version && (
                  <span className="text-xs text-amber-700">
                    Bahasa belum terpasang:{" "}
                    {state.health.components.tesseract.missing_languages.join(", ")}
                  </span>
                )}
            </div>
          </Row>
          <Row label="Versi">
            {state.info.version} · API {state.info.api_version}
          </Row>
          <Row label="Skema dokumen">
            <code className="font-mono text-xs">{state.info.document_schema}</code>
          </Row>
          <Row label="Instance ID">
            <code className="font-mono text-xs">{state.info.instance_id}</code>
          </Row>
        </dl>
      )}

      {state.kind === "ready" && <SnapshotAction />}

      {checkedAt && (
        <p className="mt-4 text-xs text-slate-400">
          Terakhir diperiksa {checkedAt.toLocaleTimeString("id-ID")}
        </p>
      )}
    </section>
  );
}

function SnapshotAction() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const create = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const snap = await api.createSnapshot("duckdb");
      setMessage(`Snapshot dibuat: data/${snap.location}/`);
    } catch (error) {
      setMessage(error instanceof Error ? `Gagal: ${error.message}` : "Gagal membuat snapshot");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-4 flex flex-col gap-2 rounded-lg bg-slate-50 p-3">
      <div className="flex items-center justify-between gap-4">
        <p className="text-xs text-slate-600">
          Database terkunci selama DPRS berjalan. Buat snapshot untuk dianalisis di DuckDB lain.
        </p>
        <button
          type="button"
          disabled={busy}
          onClick={() => void create()}
          className="shrink-0 rounded-md bg-slate-800 px-3 py-1 text-sm text-white hover:bg-slate-700 disabled:opacity-50"
        >
          {busy ? "Membuat…" : "Buat snapshot"}
        </button>
      </div>
      {message && <p className="text-xs text-slate-700">{message}</p>}
    </div>
  );
}
