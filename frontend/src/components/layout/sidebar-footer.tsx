"use client";

import { cn } from "@/components/ui/cn";
import { useSystemStatus } from "@/features/system/system-status-provider";

const UI_VERSION = process.env.NEXT_PUBLIC_DPRS_UI_VERSION ?? "dev";

/** Versions: UI from the build, backend/API/schema from GET /system/info (never guessed). */
export function SidebarFooter({ mode }: { mode: "rail" | "drawer" }) {
  const { snapshot } = useSystemStatus();
  const info = snapshot.kind === "ready" ? snapshot.info : null;
  return (
    <div className={cn("border-t border-white/10 px-4 py-3 text-[11px] leading-5 text-slate-400", mode === "rail" && "hidden lg:block")}>
      <p>UI v{UI_VERSION}</p>
      <p>{info ? `Backend v${info.version} · API ${info.api_version}` : "Backend: —"}</p>
      {info && <p className="font-mono">{info.document_schema}</p>}
    </div>
  );
}
