import { ModulePage } from "@/components/layout/module-page";
import { Section } from "@/components/ui/section";
import { StatTile } from "@/components/ui/stat-tile";
import { ProcessingTabs } from "@/features/processing/processing-tabs";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("processing");

const QUEUE_FIGURES = ["Dalam antrean", "Sedang diproses", "Berhasil", "Gagal"] as const;

export default function ProcessingCenterPage() {
  return (
    <ModulePage id="processing">
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {QUEUE_FIGURES.map((label) => (
          <StatTile key={label} label={label} value={null} hint="Belum ada data: processing engine di M4" />
        ))}
      </div>
      <Section title="Job pemrosesan" description="Antrean, hasil, dan riwayat ekstraksi teks per dokumen (native atau OCR per halaman).">
        <ProcessingTabs />
      </Section>
    </ModulePage>
  );
}
