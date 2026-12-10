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
          content: <EmptyState compact icon={FileText} title="Belum ada hasil ekstraksi" description="Markdown per halaman beserta metode (native/OCR) tampil di sini." milestone="M5–M6" />,
        },
        {
          id: "meta",
          label: "Metadata",
          content: <EmptyState compact icon={Tags} title="Belum ada metadata" description="Rumah sakit, jenis layanan, SEP, dan atribut dprs.document/1 tampil di sini." milestone="M3–M6" />,
        },
      ]}
    />
  );
}
