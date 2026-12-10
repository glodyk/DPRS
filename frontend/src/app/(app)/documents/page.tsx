import { Archive, Search } from "lucide-react";

import { ModulePage } from "@/components/layout/module-page";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, Select, TextInput } from "@/components/ui/field";
import { Section } from "@/components/ui/section";
import { DOCUMENT_STATUSES } from "@/features/documents/document-status";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("documents");

type DocumentRow = never; // defined when the repository API exists (M3–M5)
const col = (key: string, header: string, className?: string): Column<DocumentRow> => ({ key, header, className, render: () => null });
const COLUMNS = [
  col("name", "Nama file"),
  col("id", "Document ID", "w-64"),
  col("received", "Tanggal masuk", "w-40"),
  col("status", "Status baca", "w-44"),
];

export default function DocumentRepositoryPage() {
  return (
    <ModulePage id="documents">
      <Section title="Pencarian dan filter" description="Aktif setelah API repository tersedia (M3–M5).">
        <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_200px_160px_160px]">
          <Field label="Cari" htmlFor="doc-search">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-slate-400" aria-hidden />
              <TextInput id="doc-search" placeholder="Nama file atau Document ID" className="pl-8" disabled />
            </div>
          </Field>
          <Field label="Status" htmlFor="doc-status">
            <Select id="doc-status" disabled defaultValue="">
              <option value="">Semua status</option>
              {DOCUMENT_STATUSES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Masuk dari" htmlFor="doc-from">
            <TextInput id="doc-from" type="date" disabled />
          </Field>
          <Field label="Sampai" htmlFor="doc-to">
            <TextInput id="doc-to" type="date" disabled />
          </Field>
        </div>
      </Section>
      <Section title="Dokumen" description="Setiap konten PDF memiliki satu Document ID (UUIDv7) tetap sesuai standar dprs.document/1, walaupun ditemukan dengan nama file atau di folder berbeda.">
        <DataTable
          caption="Daftar dokumen"
          columns={COLUMNS}
          rows={[]}
          rowKey={() => ""}
          empty={
            <EmptyState
              icon={Archive}
              title="Belum ada dokumen di repository"
              description="Dokumen terdaftar setelah folder sumber sebuah pengajuan klaim di-scan melalui Document Input."
              milestone="Tersedia mulai M3"
            />
          }
        />
      </Section>
    </ModulePage>
  );
}
