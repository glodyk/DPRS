// Processing statuses defined by the document standard dprs.document/1
// (docs/DOCUMENT_STANDARD.md, `processing.status`). Labels are UI-only.
export const DOCUMENT_STATUSES = [
  { value: "discovered", label: "Ditemukan" },
  { value: "queued", label: "Dalam antrean" },
  { value: "processing", label: "Diproses" },
  { value: "done", label: "Selesai" },
  { value: "partial", label: "Sebagian" },
  { value: "failed", label: "Gagal" },
] as const;

export type DocumentStatus = (typeof DOCUMENT_STATUSES)[number]["value"];
