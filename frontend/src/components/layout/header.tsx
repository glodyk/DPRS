import { Menu } from "lucide-react";
import { Suspense } from "react";

import { Breadcrumb } from "./breadcrumb";
import { SystemStatusBar } from "./system-status-bar";

export function Header({ onOpenMenu }: { onOpenMenu: () => void }) {
  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-3 border-b border-slate-200 bg-white/95 px-3 backdrop-blur sm:px-5">
      <button
        type="button"
        onClick={onOpenMenu}
        aria-label="Buka menu navigasi"
        className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 md:hidden"
      >
        <Menu className="size-5" aria-hidden />
      </button>
      <div className="min-w-0 flex-1">
        <Suspense fallback={<span className="text-sm text-slate-500">DPRS</span>}>
          <Breadcrumb />
        </Suspense>
      </div>
      <SystemStatusBar />
    </header>
  );
}
