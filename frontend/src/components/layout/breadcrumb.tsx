"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { findNavItem } from "@/config/navigation";

export function Breadcrumb() {
  const pathname = usePathname();
  const item = findNavItem(pathname);
  return (
    <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm">
      <Link href="/" className="text-slate-500 hover:text-slate-800">
        DPRS
      </Link>
      <ChevronRight className="size-3.5 shrink-0 text-slate-400" aria-hidden />
      <span aria-current="page" className="truncate font-medium text-slate-900">
        {item?.label ?? "Halaman tidak ditemukan"}
      </span>
    </nav>
  );
}
