import { cn } from "./cn";

export interface Column<Row> {
  key: string;
  header: string;
  className?: string;
  render: (row: Row) => React.ReactNode;
}

/**
 * Generic table with a defined column set. With no rows it renders the header plus the
 * given empty state, so the final structure is visible before data exists.
 */
export function DataTable<Row>({
  columns,
  rows,
  rowKey,
  empty,
  caption,
}: {
  columns: Column<Row>[];
  rows: Row[];
  rowKey: (row: Row) => string;
  empty: React.ReactNode;
  caption: string;
}) {
  return (
    <div className="overflow-x-auto rounded-md border border-slate-200">
      <table className="w-full min-w-[640px] border-collapse text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-slate-50 text-xs font-medium text-slate-500">
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={cn("border-b border-slate-200 px-3 py-2 font-medium", c.className)}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="p-3">
                {empty}
              </td>
            </tr>
          ) : (
            rows.map((row) => (
              <tr key={rowKey(row)} className="border-b border-slate-100 last:border-0">
                {columns.map((c) => (
                  <td key={c.key} className={cn("px-3 py-2 text-slate-800", c.className)}>
                    {c.render(row)}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
