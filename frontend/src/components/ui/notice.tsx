import { CircleAlert, Info, TriangleAlert, type LucideIcon } from "lucide-react";

import { cn } from "./cn";

type Tone = "info" | "warning" | "error";

const TONE: Record<Tone, { box: string; icon: LucideIcon }> = {
  info: { box: "bg-blue-50 text-blue-900 ring-blue-700/10", icon: Info },
  warning: { box: "bg-amber-50 text-amber-900 ring-amber-700/15", icon: TriangleAlert },
  error: { box: "bg-red-50 text-red-900 ring-red-700/15", icon: CircleAlert },
};

export function Notice({ tone = "info", title, children, className }: { tone?: Tone; title?: string; children?: React.ReactNode; className?: string }) {
  const { box, icon: Icon } = TONE[tone];
  return (
    <div role={tone === "error" ? "alert" : "note"} className={cn("flex gap-2.5 rounded-md px-3 py-2.5 text-sm ring-1 ring-inset", box, className)}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0">
        {title && <p className="font-medium">{title}</p>}
        {children && <div className={cn("text-xs leading-relaxed", title && "mt-0.5")}>{children}</div>}
      </div>
    </div>
  );
}
