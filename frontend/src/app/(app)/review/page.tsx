import { ClipboardCheck, FileSearch, ListChecks } from "lucide-react";

import { ModulePage } from "@/components/layout/module-page";
import { EmptyState } from "@/components/ui/empty-state";
import { Section } from "@/components/ui/section";
import { ReviewTabs } from "@/features/review/review-tabs";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("review");

export default function DocumentReviewPage() {
  return (
    <ModulePage id="review">
      <Section title="Status review" description="Keputusan pemeriksaan untuk dokumen yang dipilih." bodyClassName="py-3">
        <p className="flex items-center gap-2 text-sm text-slate-500">
          <ClipboardCheck className="size-4 text-slate-400" aria-hidden />
          Belum ada dokumen dipilih. Alur dan status review ditetapkan di M6.
        </p>
      </Section>
      <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)] 2xl:grid-cols-[260px_minmax(0,1fr)_minmax(0,1fr)]">
        <Section title="Dokumen" description="Antrean review.">
          <EmptyState compact icon={ListChecks} title="Belum ada dokumen untuk direview" milestone="M6" />
        </Section>
        <Section title="Preview dokumen" description="PDF asli, halaman demi halaman." bodyClassName="min-h-[320px] flex">
          <div className="flex flex-1 flex-col">
            <EmptyState icon={FileSearch} title="Pilih dokumen untuk ditampilkan" description="Preview PDF dan navigasi halaman yang sinkron dengan hasil ekstraksi dibangun di M6." milestone="M6" />
          </div>
        </Section>
        <Section title="Hasil dan metadata" className="lg:col-span-2 2xl:col-span-1">
          <ReviewTabs />
        </Section>
      </div>
    </ModulePage>
  );
}
