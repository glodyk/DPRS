// The seven DPRS modules, defined once. Sidebar, breadcrumb, page headers and page
// metadata all read from here.
import {
  Archive,
  Cpu,
  FileChartColumn,
  FileSearch,
  FolderInput,
  LayoutDashboard,
  Settings,
  type LucideIcon,
} from "lucide-react";

export type ModuleId =
  | "dashboard"
  | "input"
  | "processing"
  | "documents"
  | "review"
  | "reports"
  | "settings";

export interface NavItem {
  id: ModuleId;
  href: string;
  label: string;
  description: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: readonly NavItem[] = [
  {
    id: "dashboard",
    href: "/",
    label: "Dashboard",
    description: "Ringkasan operasional dan status sistem DPRS.",
    icon: LayoutDashboard,
  },
  {
    id: "input",
    href: "/input",
    label: "Document Input",
    description: "Pintu masuk dokumen klaim dari folder lokal.",
    icon: FolderInput,
  },
  {
    id: "processing",
    href: "/processing",
    label: "Processing Center",
    description: "Pemantauan antrean dan hasil ekstraksi teks dokumen.",
    icon: Cpu,
  },
  {
    id: "documents",
    href: "/documents",
    label: "Document Repository",
    description: "Daftar dokumen yang sudah terdaftar di DPRS.",
    icon: Archive,
  },
  {
    id: "review",
    href: "/review",
    label: "Document Review",
    description: "Pemeriksaan hasil ekstraksi terhadap dokumen asli.",
    icon: FileSearch,
  },
  {
    id: "reports",
    href: "/reports",
    label: "Reporting & Export",
    description: "Ringkasan, statistik, dan ekspor hasil pemrosesan.",
    icon: FileChartColumn,
  },
  {
    id: "settings",
    href: "/settings",
    label: "Settings",
    description: "Konfigurasi dan informasi sistem (hanya-baca).",
    icon: Settings,
  },
];

/** "/" matches exactly; other modules match their path and anything below it. */
export function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function findNavItem(pathname: string): NavItem | undefined {
  return NAV_ITEMS.find((item) => isActive(pathname, item.href));
}

export function navItem(id: ModuleId): NavItem {
  const item = NAV_ITEMS.find((i) => i.id === id);
  if (!item) throw new Error(`Unknown module: ${id}`);
  return item;
}
