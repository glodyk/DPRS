// Browser-side checks for the secondary drag-and-drop preview. Pure: tested in file-check.test.ts.
// Only file metadata (name, size, type) is read; contents are never read or sent anywhere.

export const SUPPORTED_FORMATS = [{ extension: ".pdf", mime: "application/pdf", label: "PDF" }] as const;

export type FileCheckStatus = "supported" | "unsupported" | "empty";

export interface FileMeta {
  name: string;
  size: number;
  type: string;
}

export interface CheckedFile extends FileMeta {
  key: string;
  status: FileCheckStatus;
}

export function checkFile(file: FileMeta): FileCheckStatus {
  const lower = file.name.toLowerCase();
  const supported = SUPPORTED_FORMATS.some((f) => lower.endsWith(f.extension) || file.type === f.mime);
  if (!supported) return "unsupported";
  if (file.size === 0) return "empty";
  return "supported";
}

/** Adds newly picked files, skipping exact duplicates (same name, size, type). */
export function mergeSelection(current: CheckedFile[], picked: FileMeta[]): CheckedFile[] {
  const keys = new Set(current.map((f) => f.key));
  const added: CheckedFile[] = [];
  for (const f of picked) {
    const key = `${f.name}|${f.size}|${f.type}`;
    if (keys.has(key)) continue;
    keys.add(key);
    added.push({ name: f.name, size: f.size, type: f.type, key, status: checkFile(f) });
  }
  return [...current, ...added];
}

export const STATUS_LABEL: Record<FileCheckStatus, string> = {
  supported: "Format didukung",
  unsupported: "Format tidak didukung",
  empty: "File kosong (0 byte)",
};
