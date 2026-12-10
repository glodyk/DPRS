"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, BackendUnreachableError, systemApi } from "@/lib/api";
import type { SystemInfo } from "@/types/api";

import type { SystemSnapshot } from "./status";

/** How often /health is polled while the tab is visible. */
export const POLL_INTERVAL_MS = 15_000;

interface SystemStatusValue {
  snapshot: SystemSnapshot;
  refreshing: boolean;
  refresh: () => Promise<void>;
}

const SystemStatusContext = createContext<SystemStatusValue | null>(null);

/**
 * Single source of system status for the whole UI (header, dashboard, settings).
 * Polls GET /health; fetches GET /system/info once and again after the backend comes back.
 */
export function SystemStatusProvider({ children }: { children: React.ReactNode }) {
  const [snapshot, setSnapshot] = useState<SystemSnapshot>({ kind: "loading" });
  const [refreshing, setRefreshing] = useState(false);
  const infoRef = useRef<SystemInfo | null>(null);
  const inFlight = useRef(false);

  const refresh = useCallback(async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    setRefreshing(true);
    try {
      const health = await systemApi.health();
      if (!infoRef.current) {
        infoRef.current = await systemApi.info().catch(() => null);
      }
      setSnapshot({ kind: "ready", health, info: infoRef.current, checkedAt: new Date() });
    } catch (error) {
      infoRef.current = null; // re-read after the backend comes back (it may be another instance)
      if (error instanceof BackendUnreachableError) {
        setSnapshot({ kind: "unreachable", reason: error.reason, checkedAt: new Date() });
      } else if (error instanceof ApiError) {
        setSnapshot({
          kind: "api-error",
          code: error.problem.code,
          message: error.message,
          checkedAt: new Date(),
        });
      } else {
        setSnapshot({ kind: "api-error", code: "CLIENT_ERROR", message: String(error), checkedAt: new Date() });
      }
    } finally {
      inFlight.current = false;
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(() => void refresh(), 0);
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") void refresh();
    }, POLL_INTERVAL_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") void refresh();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [refresh]);

  const value = useMemo(() => ({ snapshot, refreshing, refresh }), [snapshot, refreshing, refresh]);
  return <SystemStatusContext value={value}>{children}</SystemStatusContext>;
}

export function useSystemStatus(): SystemStatusValue {
  const value = useContext(SystemStatusContext);
  if (!value) throw new Error("useSystemStatus must be used inside <SystemStatusProvider>");
  return value;
}
