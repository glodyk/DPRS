import { Suspense } from "react";

import { cn } from "@/components/ui/cn";

import { SidebarFooter } from "./sidebar-footer";
import { SidebarNav, SidebarNavFallback } from "./sidebar-nav";

function Brand({ mode }: { mode: "rail" | "drawer" }) {
  return (
    <div className={cn("flex h-14 items-center gap-2.5 border-b border-white/10 px-4", mode === "rail" && "justify-center lg:justify-start")}>
      <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-sky-500 text-xs font-bold tracking-wide text-slate-950">
        DP
      </span>
      <span className={cn("min-w-0 leading-tight", mode === "rail" && "hidden lg:block")}>
        <span className="block text-sm font-semibold text-white">DPRS</span>
        <span className="block truncate text-[11px] text-slate-400">Document Processing &amp; Review</span>
      </span>
    </div>
  );
}

/** Sidebar content shared by the desktop rail and the mobile drawer. */
export function Sidebar({ mode, onNavigate }: { mode: "rail" | "drawer"; onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col bg-slate-900">
      <Brand mode={mode} />
      <div className="flex-1 overflow-y-auto py-3">
        <Suspense fallback={<SidebarNavFallback mode={mode} />}>
          <SidebarNav mode={mode} onNavigate={onNavigate} />
        </Suspense>
      </div>
      <SidebarFooter mode={mode} />
    </div>
  );
}
