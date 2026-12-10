import type { IndicatorLevel } from "@/features/system/status";

import { cn } from "./cn";

export const LEVEL_DOT: Record<IndicatorLevel, string> = {
  checking: "bg-slate-300 animate-pulse",
  ok: "bg-emerald-500",
  degraded: "bg-amber-500",
  error: "bg-red-500",
  unknown: "bg-slate-400",
};

export const LEVEL_BADGE: Record<IndicatorLevel, string> = {
  checking: "bg-slate-100 text-slate-600 ring-slate-500/20",
  ok: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
  degraded: "bg-amber-50 text-amber-800 ring-amber-600/20",
  error: "bg-red-50 text-red-800 ring-red-600/20",
  unknown: "bg-slate-100 text-slate-700 ring-slate-500/20",
};

export function StatusDot({ level, className }: { level: IndicatorLevel; className?: string }) {
  return <span aria-hidden className={cn("inline-block size-2 shrink-0 rounded-full", LEVEL_DOT[level], className)} />;
}

export function StatusBadge({ level, label }: { level: IndicatorLevel; label: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        LEVEL_BADGE[level],
      )}
    >
      <StatusDot level={level} />
      {label}
    </span>
  );
}
