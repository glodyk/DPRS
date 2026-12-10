// Read statuses defined by the document standard dprs.document/1
// (docs/DOCUMENT_STANDARD.md, `processing.read_status`). Labels are UI-only.
export const DOCUMENT_STATUSES = [
  { value: "pending", label: "Belum dibaca" },
  { value: "ok", label: "Terbaca" },
  { value: "partial", label: "Sebagian halaman gagal" },
  { value: "failed", label: "Gagal dibaca" },
] as const;

export type DocumentStatus = (typeof DOCUMENT_STATUSES)[number]["value"];
