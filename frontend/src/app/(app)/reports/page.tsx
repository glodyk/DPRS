import { BarChart3, Download, FileSpreadsheet, FileText, Sheet } from "lucide-react";

import { ModulePage } from "@/components/layout/module-page";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, TextInput } from "@/components/ui/field";
import { Section } from "@/components/ui/section";
import { StatTile } from "@/components/ui/stat-tile";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("reports");

const EXPORT_FORMATS = [
  { id: "txt", label: "TXT", description: "Ringkasan hasil pemeriksaan per pengajuan klaim", icon: FileText },
  { id: "xlsx", label: "Excel (.xlsx)", description: "Rekap hasil pemeriksaan per berkas klaim", icon: FileSpreadsheet },
  { id: "csv", label: "CSV", description: "Rekap untuk diolah aplikasi lain", icon: Sheet },
] as const;

export default function ReportingPage() {
  return (
    <ModulePage id="reports">
      <Section title="Periode" description="Filter laporan berdasarkan periode pengajuan klaim. Aktif di M9.">
        <div className="grid gap-3 sm:grid-cols-[160px_160px]">
          <Field label="Dari" htmlFor="report-from">
            <TextInput id="report-from" type="date" disabled />
          </Field>
          <Field label="Sampai" htmlFor="report-to">
            <TextInput id="report-to" type="date" disabled />
          </Field>
        </div>
      </Section>
      <Section title="Ringkasan dokumen">
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {["Dokumen masuk", "Selesai diproses", "Sebagian / gagal", "Hasil dikonfirmasi"].map((label) => (
            <StatTile key={label} label={label} value={null} hint="Belum ada data: laporan di M9" />
          ))}
        </div>
      </Section>
      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Statistik pemrosesan" description="Halaman native vs OCR, durasi, kegagalan.">
          <EmptyState compact icon={BarChart3} title="Belum ada statistik pemrosesan" milestone="M9" />
        </Section>
        <Section title="Statistik review" description="Hasil pemeriksaan per status review.">
          <EmptyState compact icon={BarChart3} title="Belum ada statistik review" milestone="M9" />
        </Section>
      </div>
      <Section title="Export" description="File export dibuat di komputer ini; tidak ada yang dikirim ke layanan eksternal. Export tidak memuat identitas pasien atau nama file sumber.">
        <ul className="divide-y divide-slate-100">
          {EXPORT_FORMATS.map(({ id, label, description, icon: Icon }) => (
            <li key={id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
              <span className="flex items-center gap-3">
                <Icon className="size-4 text-slate-400" aria-hidden />
                <span>
                  <span className="block text-sm font-medium text-slate-800">{label}</span>
                  <span className="block text-xs text-slate-500">{description}</span>
                </span>
              </span>
              <Button disabled title="Export tersedia di M9">
                <Download className="size-4" aria-hidden /> Export
              </Button>
            </li>
          ))}
        </ul>
      </Section>
    </ModulePage>
  );
}
