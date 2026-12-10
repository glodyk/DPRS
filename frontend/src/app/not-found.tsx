import { FileQuestion } from "lucide-react";
import Link from "next/link";

import { AppShell } from "@/components/layout/app-shell";
import { EmptyState } from "@/components/ui/empty-state";

export default function NotFound() {
  return (
    <AppShell>
      <EmptyState icon={FileQuestion} title="Halaman tidak ditemukan" description="Alamat ini bukan bagian dari modul DPRS.">
        <Link href="/" className="mt-2 text-sm font-medium text-blue-800 hover:underline">
          Kembali ke Dashboard
        </Link>
      </EmptyState>
    </AppShell>
  );
}
