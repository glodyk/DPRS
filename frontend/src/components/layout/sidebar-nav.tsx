"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/components/ui/cn";
import { NAV_ITEMS, isActive } from "@/config/navigation";

/**
 * Module links with active state. `compact` = icon rail (md), labels visible from lg.
 * Rendered inside <Suspense> by the shell (usePathname + cacheComponents).
 */
export function SidebarNav({ mode, onNavigate }: { mode: "rail" | "drawer"; onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Modul DPRS" className="flex flex-col gap-0.5 px-2">
      {NAV_ITEMS.map((item) => {
        const active = isActive(pathname, item.href);
        const Icon = item.icon;
        return (
          <Link
            key={item.id}
            href={item.href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            title={mode === "rail" ? `${item.label}: ${item.description}` : item.description}
            className={cn(
              "group relative flex items-center gap-3 rounded-md px-2.5 py-2 text-sm font-medium transition-colors",
              "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-blue-300",
              active ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white",
              mode === "rail" && "justify-center lg:justify-start",
            )}
          >
            {active && <span aria-hidden className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-sky-400" />}
            <Icon className={cn("size-[18px] shrink-0", active ? "text-sky-300" : "text-slate-400 group-hover:text-slate-200")} aria-hidden />
            <span className={cn("truncate", mode === "rail" && "sr-only lg:not-sr-only")}>{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

/** Static fallback while the pathname resolves: same links, no active state. */
export function SidebarNavFallback({ mode }: { mode: "rail" | "drawer" }) {
  return (
    <nav aria-label="Modul DPRS" className="flex flex-col gap-0.5 px-2">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <Link
            key={item.id}
            href={item.href}
            className={cn(
              "flex items-center gap-3 rounded-md px-2.5 py-2 text-sm font-medium text-slate-300",
              mode === "rail" && "justify-center lg:justify-start",
            )}
          >
            <Icon className="size-[18px] shrink-0 text-slate-400" aria-hidden />
            <span className={cn("truncate", mode === "rail" && "sr-only lg:not-sr-only")}>{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
