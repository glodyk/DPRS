"use client";

import { DescriptionList } from "@/components/ui/description-list";
import { Notice } from "@/components/ui/notice";
import { StatusBadge } from "@/components/ui/status-dot";
import { Tabs } from "@/components/ui/tabs";
import { databaseIndicator, ocrIndicator, applicationIndicator } from "@/features/system/status";
import { SystemDataGate } from "@/features/system/system-data-gate";
import { useSystemStatus } from "@/features/system/system-status-provider";
import { API_BASE_URL } from "@/lib/api";
import { formatTime } from "@/lib/format";

import { SnapshotAction } from "./snapshot-action";

const UI_VERSION = process.env.NEXT_PUBLIC_DPRS_UI_VERSION ?? "dev";
const NOT_SET = <span className="text-slate-400">Belum dikonfigurasi (M4)</span>;
const code = (v: string) => <code className="font-mono text-xs">{v}</code>;

function General() {
  return (
    <SystemDataGate>
      {({ health, info }) => (
        <DescriptionList
          items={[
            { label: "Layanan", value: health.service },
            { label: "Versi backend", value: health.version },
            { label: "Versi UI", value: UI_VERSION },
            { label: "Versi API", value: health.api_version },
            { label: "Standar dokumen", value: info ? code(info.document_schema) : "—" },
            { label: "Mode", value: "Lokal, satu pengguna; backend hanya di loopback" },
            { label: "Alamat API", value: code(API_BASE_URL) },
          ]}
        />
      )}
    </SystemDataGate>
  );
}

function Storage() {
  return (
    <div className="flex flex-col gap-4">
      <DescriptionList
        items={[
          { label: "Lokasi data", value: <>Diatur lewat {code("DPRS_DATA_DIR")} di {code(".env")}. Path tidak ditampilkan oleh API (ADR-25).</> },
          { label: "Isi folder data", value: <>{code("dprs.duckdb")}, {code("documents/<document_id>/")}, {code("backups/")}, {code("snapshots/")}, {code("exports/")}, {code("logs/")}, {code("temp/")}</> },
          { label: "Backup otomatis", value: "Dibuat sebelum migrasi skema database" },
        ]}
      />
      <SnapshotAction />
    </div>
  );
}

function OcrEngine() {
  const { snapshot } = useSystemStatus();
  return (
    <SystemDataGate>
      {({ health }) => {
        const t = health.components.tesseract;
        const ind = ocrIndicator(snapshot);
        return (
          <DescriptionList
            items={[
              { label: "Status Tesseract", value: <StatusBadge level={ind.level} label={ind.label} /> },
              { label: "Versi Tesseract", value: t.version ?? "Tidak ditemukan" },
              { label: "Bahasa OCR (wajib)", value: t.required_languages.join("+") || "—" },
              { label: "Bahasa terpasang", value: t.languages.join(", ") || "—" },
              { label: "Bahasa belum terpasang", value: t.missing_languages.length ? t.missing_languages.join(", ") : "Tidak ada" },
              { label: "Engine OCR", value: "PyMuPDF get_textpage_ocr (acuan, ADR-11); parameter ditetapkan lewat benchmark M4" },
              { label: "Lokasi Tesseract", value: <>Diatur lewat {code("DPRS_TESSERACT_CMD")} di {code(".env")}</> },
              ...(t.detail ? [{ label: "Keterangan", value: t.detail }] : []),
            ]}
          />
        );
      }}
    </SystemDataGate>
  );
}

function Processing() {
  const { snapshot } = useSystemStatus();
  return (
    <SystemDataGate>
      {({ health }) => {
        const db = health.components.database;
        const ind = databaseIndicator(snapshot);
        return (
          <DescriptionList
            items={[
              { label: "Database", value: <span className="flex flex-wrap items-center gap-2">{db.engine} {db.version ?? ""} <StatusBadge level={ind.level} label={ind.label} /></span> },
              { label: "Versi skema", value: db.schema_version ?? "—" },
              { label: "Batas memori DuckDB", value: <>{db.memory_limit ?? "—"} ({code("DPRS_DB_MEMORY_LIMIT")})</> },
              { label: "Thread DuckDB", value: <>{db.threads ?? "—"} ({code("DPRS_DB_THREADS")})</> },
              { label: "Writer database", value: db.writer_running ? "Berjalan" : "Tidak berjalan" },
              { label: "Worker pemrosesan", value: NOT_SET },
              { label: "Timeout per halaman", value: NOT_SET },
            ]}
          />
        );
      }}
    </SystemDataGate>
  );
}

function SystemInformation() {
  const { snapshot } = useSystemStatus();
  return (
    <SystemDataGate>
      {({ info }) => {
        const app = applicationIndicator(snapshot);
        return (
          <DescriptionList
            items={[
              { label: "Status keseluruhan", value: <StatusBadge level={app.level} label={app.label} /> },
              { label: "Instance ID", value: info ? code(info.instance_id) : "—" },
              { label: "Capabilities", value: info ? info.capabilities.join(", ") : "—" },
              { label: "Terakhir diperiksa", value: snapshot.kind === "ready" ? formatTime(snapshot.checkedAt) : "—" },
            ]}
          />
        );
      }}
    </SystemDataGate>
  );
}

export function SettingsTabs() {
  return (
    <div className="flex flex-col gap-4">
      <Notice>
        Pengaturan hanya-baca di M2. Untuk mengubah, edit {code(".env")} lalu jalankan ulang DPRS.
      </Notice>
      <Tabs
        label="Kelompok pengaturan"
        items={[
          { id: "general", label: "General", content: <General /> },
          { id: "storage", label: "Storage", content: <Storage /> },
          { id: "ocr", label: "OCR Engine", content: <OcrEngine /> },
          { id: "processing", label: "Processing", content: <Processing /> },
          { id: "system", label: "System Information", content: <SystemInformation /> },
        ]}
      />
    </div>
  );
}
