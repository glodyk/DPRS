"use client";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import type { HealthResponse, SystemInfo } from "@/types/api";

import { useSystemStatus } from "./system-status-provider";

/**
 * Renders `children` only with real data from GET /health (+ /system/info); otherwise the
 * matching loading / backend-unavailable / error state. Never renders placeholder values.
 */
export function SystemDataGate({
  children,
}: {
  children: (data: { health: HealthResponse; info: SystemInfo | null }) => React.ReactNode;
}) {
  const { snapshot, refresh, refreshing } = useSystemStatus();
  const retry = (
    <Button className="mt-2" onClick={() => void refresh()} disabled={refreshing}>
      {refreshing ? "Memeriksa…" : "Coba lagi"}
    </Button>
  );

  switch (snapshot.kind) {
    case "loading":
      return <SkeletonRows rows={4} />;
    case "unreachable":
      return (
        <Notice tone="error" title="Backend tidak terhubung">
          {snapshot.reason === "timeout"
            ? "Backend tidak menjawab dalam 5 detik."
            : "Backend DPRS tidak dapat dihubungi di 127.0.0.1:8000."}{" "}
          Jalankan <code className="font-mono">scripts\dev.ps1</code> (Windows) atau{" "}
          <code className="font-mono">scripts/dev.sh</code>, lalu coba lagi.
          <div>{retry}</div>
        </Notice>
      );
    case "api-error":
      return (
        <Notice tone="error" title="Backend mengembalikan error">
          <code className="font-mono">{snapshot.code}</code>: {snapshot.message}
          <div>{retry}</div>
        </Notice>
      );
    case "ready":
      return <>{children({ health: snapshot.health, info: snapshot.info })}</>;
  }
}
