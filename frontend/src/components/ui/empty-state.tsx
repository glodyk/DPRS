import { Inbox, type LucideIcon } from "lucide-react";

import { cn } from "./cn";

/**
 * Explicit "no data yet" placeholder. States why the area is empty and, when known,
 * which milestone fills it. Never shows sample data.
 */
export function EmptyState({
  title,
  description,
  milestone,
  icon: Icon = Inbox,
  compact = false,
  children,
}: {
  title: string;
  description?: string;
  milestone?: string;
  icon?: LucideIcon;
  compact?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-md border border-dashed border-slate-200 bg-slate-50/60 text-center",
        compact ? "gap-1.5 px-4 py-6" : "gap-2 px-6 py-10",
      )}
    >
      <Icon className={cn("text-slate-400", compact ? "size-5" : "size-7")} aria-hidden />
      <p className="text-sm font-medium text-slate-700">{title}</p>
      {description && <p className="max-w-md text-xs text-slate-500">{description}</p>}
      {milestone && (
        <span className="mt-1 rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-slate-500 ring-1 ring-slate-200">
          {milestone}
        </span>
      )}
      {children}
    </div>
  );
}
