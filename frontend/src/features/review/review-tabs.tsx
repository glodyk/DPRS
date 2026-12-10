"use client";

import { FileText, Tags } from "lucide-react";

import { EmptyState } from "@/components/ui/empty-state";
import { Tabs } from "@/components/ui/tabs";

export function ReviewTabs() {
  return (
    <Tabs
      label="Hasil dokumen"
      items={[
        {
          id: "text",
          label: "Hasil ekstraksi",
          content: <EmptyState compact icon={FileText} title="Belum ada hasil ekstraksi" description="Teks per halaman beserta metode (native/OCR) tampil di sini; Markdown final dan field terstruktur menyusul." milestone="M5–M7" />,
        },
        {
          id: "meta",
          label: "Metadata",
          content: <EmptyState compact icon={Tags} title="Belum ada metadata" description="Metadata file (dprs.document/1: SHA-256, jumlah halaman, lokasi dan nama file), pengajuan klaim, serta penugasan segmen ke berkas klaim per episode SEP. Nomor SEP, faskes, dan jenis layanan dari nama file atau folder hanya tampil sebagai dugaan." milestone="M3–M7" />,
        },
      ]}
    />
  );
}
