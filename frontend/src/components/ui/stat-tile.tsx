/**
 * A single operational figure. `value === null` means the data does not exist yet:
 * it shows "—" and says so, instead of a 0 that would read as a fact.
 */
export function StatTile({ label, value, hint }: { label: string; value: number | null; hint?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-4 py-3">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
        {value === null ? <span className="text-slate-300">—</span> : value.toLocaleString("id-ID")}
      </p>
      <p className="mt-0.5 text-[11px] text-slate-400">{value === null ? (hint ?? "Belum ada data") : hint}</p>
    </div>
  );
}
