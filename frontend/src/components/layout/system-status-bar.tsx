"use client";

import { RefreshCw } from "lucide-react";

import { cn } from "@/components/ui/cn";
import { StatusDot } from "@/components/ui/status-dot";
import {
  applicationIndicator,
  databaseIndicator,
  ocrIndicator,
  type Indicator,
} from "@/features/system/status";
import { useSystemStatus } from "@/features/system/system-status-provider";
import { API_BASE_URL } from "@/lib/api";
import { formatTime, shortId } from "@/lib/format";

const API_HOST = new URL(API_BASE_URL).hostname;

/** One header indicator. Details appear on hover and on keyboard focus. */
function IndicatorChip({ name, indicator, checkedAt }: { name: string; indicator: Indicator; checkedAt: Date | null }) {
  return (
    <div className="group relative">
      <button
        type="button"
        aria-label={`${name}: ${indicator.label}`}
        className="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-slate-700 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-blue-700"
      >
        <StatusDot level={indicator.level} />
        <span className="hidden font-medium xl:inline">{name}</span>
        <span className="hidden text-slate-500 sm:inline">{indicator.label}</span>
      </button>
      <div
        role="tooltip"
        className="invisible absolute right-0 top-full z-30 mt-1 w-64 rounded-md border border-slate-200 bg-white p-3 text-xs opacity-0 shadow-lg transition-opacity group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100"
      >
        <p className="flex items-center gap-1.5 font-medium text-slate-900">
          <StatusDot level={indicator.level} /> {name}: {indicator.label}
        </p>
        {indicator.details.length > 0 && (
          <ul className="mt-1.5 space-y-0.5 text-slate-600">
            {indicator.details.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        )}
        {checkedAt && <p className="mt-2 text-[11px] text-slate-400">Diperiksa {formatTime(checkedAt)}</p>}
      </div>
    </div>
  );
}

export function SystemStatusBar() {
  const { snapshot, refresh, refreshing } = useSystemStatus();
  const checkedAt = snapshot.kind === "loading" ? null : snapshot.checkedAt;
  const info = snapshot.kind === "ready" ? snapshot.info : null;
  return (
    <div className="flex items-center gap-0.5 sm:gap-1">
      <IndicatorChip name="Aplikasi" indicator={applicationIndicator(snapshot)} checkedAt={checkedAt} />
      <IndicatorChip name="Database" indicator={databaseIndicator(snapshot)} checkedAt={checkedAt} />
      <IndicatorChip name="OCR" indicator={ocrIndicator(snapshot)} checkedAt={checkedAt} />
      <button
        type="button"
        onClick={() => void refresh()}
        disabled={refreshing}
        aria-label="Periksa status sekarang"
        title="Periksa status sekarang"
        className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800 disabled:opacity-50"
      >
        <RefreshCw className={cn("size-3.5", refreshing && "animate-spin")} aria-hidden />
      </button>
      <span className="mx-1 hidden h-5 w-px bg-slate-200 md:block" aria-hidden />
      <div className="hidden text-right leading-tight md:block" title={info ? `Instance ID: ${info.instance_id}` : undefined}>
        <p className="text-[11px] text-slate-500">Lokal · {API_HOST}</p>
        <p className="font-mono text-xs text-slate-700">{info ? `Instance ${shortId(info.instance_id)}` : "Instance —"}</p>
      </div>
    </div>
  );
}
