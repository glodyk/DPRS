import { History } from "lucide-react";

import { ModulePage } from "@/components/layout/module-page";
import { EmptyState } from "@/components/ui/empty-state";
import { Section } from "@/components/ui/section";
import { StatTile } from "@/components/ui/stat-tile";
import { SystemSummary } from "@/features/dashboard/system-summary";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("dashboard");

// Document figures stay null until the document and job APIs exist (M3/M4).
const DOCUMENT_FIGURES = [
  { label: "Total dokumen" },
  { label: "Menunggu pemrosesan" },
  { label: "Berhasil diproses" },
  { label: "Perlu review" },
] as const;

export default function DashboardPage() {
  return (
    <ModulePage id="dashboard">
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {DOCUMENT_FIGURES.map((f) => (
          <StatTile key={f.label} label={f.label} value={null} hint="Belum ada data: API dokumen mulai M3" />
        ))}
      </div>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <Section title="Aktivitas pemrosesan terbaru" description="Job dan dokumen yang terakhir diproses.">
          <EmptyState
            icon={History}
            title="Belum ada aktivitas pemrosesan"
            description="Aktivitas akan muncul setelah dokumen dimasukkan dan diproses."
            milestone="Tersedia mulai M3–M4"
          />
        </Section>
        <SystemSummary />
      </div>
    </ModulePage>
  );
}
