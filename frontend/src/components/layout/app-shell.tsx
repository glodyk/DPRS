"use client";

import { X } from "lucide-react";
import { useEffect, useState } from "react";

import { SystemStatusProvider } from "@/features/system/system-status-provider";

import { Header } from "./header";
import { Sidebar } from "./sidebar";

/**
 * Application shell: sidebar (240 px from lg, 64 px icon rail on md, drawer below md),
 * sticky header with breadcrumb and live system status, and the page content.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawerOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawerOpen]);

  return (
    <SystemStatusProvider>
      <div className="flex min-h-screen bg-slate-50">
        <aside className="sticky top-0 hidden h-screen shrink-0 md:block md:w-16 lg:w-60">
          <Sidebar mode="rail" />
        </aside>

        {drawerOpen && (
          <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Navigasi">
            <button type="button" aria-label="Tutup menu" className="absolute inset-0 bg-slate-950/40" onClick={() => setDrawerOpen(false)} />
            <div className="relative h-full w-64 shadow-xl">
              <Sidebar mode="drawer" onNavigate={() => setDrawerOpen(false)} />
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Tutup menu"
                className="absolute right-2 top-3 rounded-md p-1.5 text-slate-300 hover:bg-white/10"
              >
                <X className="size-4" aria-hidden />
              </button>
            </div>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <Header onOpenMenu={() => setDrawerOpen(true)} />
          <main id="konten" className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
            {children}
          </main>
        </div>
      </div>
    </SystemStatusProvider>
  );
}
