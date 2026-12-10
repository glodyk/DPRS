"use client";

import { FileText, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/components/ui/cn";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { formatBytes } from "@/lib/format";

import { STATUS_LABEL, SUPPORTED_FORMATS, mergeSelection, type CheckedFile } from "./file-check";

const COLUMNS: Column<CheckedFile>[] = [
  { key: "name", header: "Nama file", render: (f) => <span className="break-all">{f.name}</span> },
  { key: "size", header: "Ukuran", className: "w-28 tabular-nums", render: (f) => formatBytes(f.size) },
  { key: "type", header: "Jenis", className: "w-40", render: (f) => f.type || "—" },
  {
    key: "status",
    header: "Pemeriksaan",
    className: "w-48",
    render: (f) => (
      <span className={cn("text-xs font-medium", f.status === "supported" ? "text-emerald-700" : "text-amber-700")}>
        {STATUS_LABEL[f.status]}
      </span>
    ),
  },
  { key: "stored", header: "Status DPRS", className: "w-40", render: () => <span className="text-xs text-slate-500">Belum dimasukkan</span> },
];

/**
 * Secondary drag-and-drop area. Files stay in this browser tab's memory: only name, size and
 * type are read, nothing is uploaded, stored or logged (file names may contain patient names).
 */
export function FilePreview() {
  const [files, setFiles] = useState<CheckedFile[]>([]);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const add = (list: FileList | null) => {
    if (!list) return;
    setFiles((cur) => mergeSelection(cur, Array.from(list, (f) => ({ name: f.name, size: f.size, type: f.type }))));
  };

  const supported = files.filter((f) => f.status === "supported").length;

  return (
    <div className="flex flex-col gap-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          add(e.dataTransfer.files);
        }}
        className={cn(
          "flex flex-col items-center justify-center gap-2 rounded-md border-2 border-dashed px-6 py-8 text-center transition-colors",
          dragging ? "border-blue-700 bg-blue-50" : "border-slate-300 bg-slate-50/60",
        )}
      >
        <Upload className="size-6 text-slate-400" aria-hidden />
        <p className="text-sm font-medium text-slate-700">Tarik file ke sini untuk pratinjau</p>
        <p className="text-xs text-slate-500">
          Format didukung: {SUPPORTED_FORMATS.map((f) => f.label).join(", ")}. File hanya diperiksa di browser ini.
        </p>
        <input
          ref={input}
          type="file"
          multiple
          accept={SUPPORTED_FORMATS.map((f) => `${f.extension},${f.mime}`).join(",")}
          className="sr-only"
          id="file-picker"
          onChange={(e) => {
            add(e.target.files);
            e.target.value = "";
          }}
        />
        <Button className="mt-1" onClick={() => input.current?.click()}>
          <FileText className="size-4" aria-hidden /> Pilih file
        </Button>
      </div>

      <DataTable
        caption="File yang dipilih"
        columns={COLUMNS}
        rows={files}
        rowKey={(f) => f.key}
        empty={<EmptyState compact title="Belum ada file dipilih" description="Pilih atau tarik file PDF untuk melihat pemeriksaan formatnya." />}
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-slate-500">
          {files.length === 0 ? "Tidak ada file." : `${files.length} file dipilih, ${supported} dengan format didukung.`}
        </p>
        <div className="flex gap-2">
          <Button variant="ghost" onClick={() => setFiles([])} disabled={files.length === 0}>
            <Trash2 className="size-4" aria-hidden /> Kosongkan
          </Button>
          <Button variant="primary" disabled title="Ingestion dokumen tersedia di M3">
            Masukkan ke DPRS
          </Button>
        </div>
      </div>
    </div>
  );
}
