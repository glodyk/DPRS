import { FolderSearch } from "lucide-react";

import { ModulePage } from "@/components/layout/module-page";
import { Button } from "@/components/ui/button";
import { Field, TextInput } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Section } from "@/components/ui/section";
import { FilePreview } from "@/features/input/file-preview";
import { moduleMetadata } from "@/lib/page-metadata";

export const metadata = moduleMetadata("input");

export default function DocumentInputPage() {
  return (
    <ModulePage id="input">
      <Notice title="Ingestion belum aktif di M2">
        Halaman ini menampilkan struktur Document Input. Belum ada dokumen yang dibaca, disalin, atau
        disimpan oleh DPRS. Pengajuan klaim dan scan folder diimplementasikan di M3 (Claim Submission & Document Input).
      </Notice>

      <Section
        title="Folder sumber (alur utama)"
        description="DPRS membaca berkas klaim langsung dari folder lokal yang didaftarkan ke sebuah pengajuan klaim. Jenis klaim (RI atau RJ) ditetapkan pada pengajuan; nama folder dan nama file hanya menjadi dugaan sampai dikonfirmasi isi dokumen atau petugas."
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <Field label="Path folder" htmlFor="source-folder" className="flex-1">
            <TextInput id="source-folder" placeholder="Contoh: D:\Klaim\2026-11" disabled />
          </Field>
          <Button variant="primary" disabled title="Scan folder tersedia di M3">
            <FolderSearch className="size-4" aria-hidden /> Scan folder
          </Button>
        </div>
        <p className="mt-2 text-xs text-slate-500">
          Tersedia di M3: pengajuan klaim, scan rekursif, dugaan dari nama folder dan nama file (bukan fakta), dan daftar file sebelum diproses.
        </p>
      </Section>

      <Section
        title="Pratinjau file (sekunder)"
        description="Untuk memeriksa format beberapa file secara cepat. Cara memasukkan file dari sini ditentukan di M3."
      >
        <FilePreview />
      </Section>
    </ModulePage>
  );
}
