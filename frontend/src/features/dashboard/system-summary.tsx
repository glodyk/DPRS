"use client";

import { RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Section } from "@/components/ui/section";
import { StatusBadge } from "@/components/ui/status-dot";
import { applicationIndicator, databaseIndicator, ocrIndicator } from "@/features/system/status";
import { SystemDataGate } from "@/features/system/system-data-gate";
import { useSystemStatus } from "@/features/system/system-status-provider";
import { formatTime } from "@/lib/format";

export function SystemSummary() {
  const { snapshot, refresh, refreshing } = useSystemStatus();
  const checkedAt = snapshot.kind === "loading" ? null : snapshot.checkedAt;
  return (
    <Section
      title="Status sistem"
      description={checkedAt ? `Dari GET /api/v1/health · diperiksa ${formatTime(checkedAt)}` : "Dari GET /api/v1/health"}
      actions={
        <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => void refresh()} disabled={refreshing} aria-label="Periksa ulang status">
          <RefreshCw className="size-3.5" aria-hidden /> Periksa
        </Button>
      }
    >
      <SystemDataGate>
        {() => (
          <ul className="divide-y divide-slate-100">
            {[
              { name: "Aplikasi", ind: applicationIndicator(snapshot) },
              { name: "Database", ind: databaseIndicator(snapshot) },
              { name: "OCR (Tesseract)", ind: ocrIndicator(snapshot) },
            ].map(({ name, ind }) => (
              <li key={name} className="flex items-start justify-between gap-3 py-2.5">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-slate-800">{name}</p>
                  <p className="text-xs text-slate-500">{ind.details.join(" · ")}</p>
                </div>
                <StatusBadge level={ind.level} label={ind.label} />
              </li>
            ))}
          </ul>
        )}
      </SystemDataGate>
    </Section>
  );
}
