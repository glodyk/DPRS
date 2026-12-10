import { History } from "lucide-react";

import { ModulePage } from "@/components/layout/module-page";
import { EmptyState } from "@/components/ui/empty-state";
import { Section } from "@/components/ui/section";
import { StatTile } from "@/components/ui/stat-tile";
import { SystemSummary } from "@/features/dashboard/system-summary";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("dashboard");

// Document figures stay null until the document API (M3), the extraction engine (M5) and the
// review workspace (M9) exist.
const DOCUMENT_FIGURES = [
  { label: "Total dokumen", hint: "Belum ada data: registrasi dokumen mulai M3" },
  { label: "Menunggu pemrosesan", hint: "Belum ada data: pemrosesan mulai M5" },
  { label: "Berhasil diproses", hint: "Belum ada data: pemrosesan mulai M5" },
  { label: "Perlu review", hint: "Belum ada data: review mulai M9" },
] as const;

export default function DashboardPage() {
  return (
    <ModulePage id="dashboard">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {DOCUMENT_FIGURES.map((f) => (
          <StatTile key={f.label} label={f.label} value={null} hint={f.hint} />
        ))}
      </div>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <Section title="Aktivitas pemrosesan terbaru" description="Job dan dokumen yang terakhir diproses.">
          <EmptyState
            icon={History}
            title="Belum ada aktivitas pemrosesan"
            description="Aktivitas akan muncul setelah dokumen dimasukkan dan diproses."
            milestone="Tersedia mulai M5"
          />
        </Section>
        <SystemSummary />
      </div>
    </ModulePage>
  );
}
