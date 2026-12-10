"use client";

import { Cpu } from "lucide-react";

import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { Tabs } from "@/components/ui/tabs";

// Column set planned for M5 (Extraction Engine) jobs. No row type exists yet, so rows are always empty.
type JobRow = never;

const col = (key: string, header: string, className?: string): Column<JobRow> => ({
  key,
  header,
  className,
  render: () => null,
});

const QUEUE_COLUMNS = [
  col("document", "Dokumen"),
  col("id", "Document ID", "w-56"),
  col("pages", "Halaman", "w-24"),
  col("progress", "Progres", "w-40"),
  col("status", "Status", "w-32"),
  col("since", "Masuk antrean", "w-36"),
];
const DONE_COLUMNS = [
  col("document", "Dokumen"),
  col("id", "Document ID", "w-56"),
  col("method", "Metode (native/OCR)", "w-44"),
  col("pages", "Halaman", "w-24"),
  col("finished", "Selesai", "w-36"),
];
const FAILED_COLUMNS = [
  col("document", "Dokumen"),
  col("id", "Document ID", "w-56"),
  col("reason", "Penyebab"),
  col("attempts", "Percobaan", "w-24"),
  col("failed", "Waktu", "w-36"),
];
const HISTORY_COLUMNS = [
  col("job", "Job"),
  col("started", "Mulai", "w-36"),
  col("duration", "Durasi", "w-28"),
  col("documents", "Dokumen", "w-24"),
  col("result", "Hasil", "w-40"),
];

function table(columns: Column<JobRow>[], caption: string, title: string) {
  return (
    <DataTable
      caption={caption}
      columns={columns}
      rows={[]}
      rowKey={() => ""}
      empty={<EmptyState compact icon={Cpu} title={title} description="Extraction Engine (native/OCR per halaman, antrean, retry, recovery) dibangun di M5." milestone="Tersedia di M5" />}
    />
  );
}

export function ProcessingTabs() {
  return (
    <Tabs
      label="Status pemrosesan"
      items={[
        { id: "queue", label: "Antrean", content: table(QUEUE_COLUMNS, "Antrean pemrosesan", "Antrean kosong") },
        { id: "done", label: "Berhasil", content: table(DONE_COLUMNS, "Dokumen berhasil diproses", "Belum ada dokumen yang berhasil diproses") },
        { id: "failed", label: "Gagal", content: table(FAILED_COLUMNS, "Dokumen gagal diproses", "Belum ada dokumen yang gagal") },
        { id: "history", label: "Riwayat", content: table(HISTORY_COLUMNS, "Riwayat pemrosesan", "Belum ada riwayat pemrosesan") },
      ]}
    />
  );
}
