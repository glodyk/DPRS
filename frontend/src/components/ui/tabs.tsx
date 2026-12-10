"use client";

import { useId, useState } from "react";

import { cn } from "./cn";

export interface TabItem {
  id: string;
  label: string;
  content: React.ReactNode;
}

/** Accessible tabs (roving focus with arrow keys). Content of inactive tabs is not rendered. */
export function Tabs({ items, label }: { items: TabItem[]; label: string }) {
  const [active, setActive] = useState(items[0]?.id);
  const base = useId();
  const index = Math.max(0, items.findIndex((t) => t.id === active));

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const next = (index + (e.key === "ArrowRight" ? 1 : items.length - 1)) % items.length;
    setActive(items[next].id);
    document.getElementById(`${base}-tab-${items[next].id}`)?.focus();
  };

  return (
    <div>
      <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-slate-200" onKeyDown={onKeyDown}>
        {items.map((t) => {
          const selected = t.id === items[index].id;
          return (
            <button
              key={t.id}
              id={`${base}-tab-${t.id}`}
              role="tab"
              type="button"
              aria-selected={selected}
              aria-controls={`${base}-panel-${t.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setActive(t.id)}
              className={cn(
                "-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium",
                selected ? "border-blue-800 text-blue-900" : "border-transparent text-slate-500 hover:text-slate-800",
              )}
            >
              {t.label}
            </button>
          );
        })}
      </div>
      <div
        role="tabpanel"
        id={`${base}-panel-${items[index].id}`}
        aria-labelledby={`${base}-tab-${items[index].id}`}
        className="pt-4"
      >
        {items[index].content}
      </div>
    </div>
  );
}
