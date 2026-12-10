"use client";

import { Camera } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { systemApi } from "@/lib/api";

/** M1 feature (POST /api/v1/system/snapshots), moved here from the old status page. */
export function SnapshotAction() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const create = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const snap = await systemApi.createSnapshot("duckdb");
      setMessage({ ok: true, text: `Snapshot dibuat: data/${snap.location}/ (${snap.files.join(", ")})` });
    } catch (error) {
      setMessage({ ok: false, text: error instanceof Error ? `Gagal: ${error.message}` : "Gagal membuat snapshot" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-2 rounded-md bg-slate-50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-xl text-xs text-slate-600">
          Database DuckDB terkunci selama DPRS berjalan. Buat snapshot untuk dianalisis dengan DuckDB CLI atau DBeaver.
        </p>
        <Button variant="primary" disabled={busy} onClick={() => void create()}>
          <Camera className="size-4" aria-hidden /> {busy ? "Membuat…" : "Buat snapshot"}
        </Button>
      </div>
      {message && <p className={message.ok ? "text-xs text-emerald-800" : "text-xs text-red-800"}>{message.text}</p>}
    </div>
  );
}
