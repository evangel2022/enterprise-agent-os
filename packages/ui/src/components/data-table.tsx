import type { ReactNode } from "react";

import { cn } from "../lib/utils";
import { Skeleton } from "./skeleton";

export interface DataTableColumn<T> {
  id: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  className?: string;
  headerClassName?: string;
}

interface DataTableProps<T> {
  columns: ReadonlyArray<DataTableColumn<T>>;
  rows: readonly T[];
  getRowKey: (row: T) => string;
  ariaLabel: string;
  caption?: string;
  emptyState?: ReactNode;
  isLoading?: boolean;
  loadingRows?: number;
  className?: string;
}

export function DataTable<T>({
  columns,
  rows,
  getRowKey,
  ariaLabel,
  caption,
  emptyState,
  isLoading = false,
  loadingRows = 5,
  className,
}: DataTableProps<T>) {
  return (
    <div className={cn("w-full overflow-x-auto", className)}>
      <table
        className="w-full min-w-[720px] border-collapse text-left"
        aria-label={ariaLabel}
        aria-busy={isLoading || undefined}
      >
        <caption className="sr-only">{caption ?? ariaLabel}</caption>
        <thead>
          <tr className="border-b border-line">
            {columns.map((column) => (
              <th
                key={column.id}
                scope="col"
                className={cn(
                  "px-5 py-3 text-[11px] font-semibold uppercase tracking-[0.055em] text-ink-subtle",
                  column.headerClassName,
                )}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {isLoading
            ? Array.from({ length: loadingRows }, (_, rowIndex) => (
                <tr
                  key={`loading-${String(rowIndex)}`}
                  className="border-b border-line last:border-0"
                >
                  {columns.map((column) => (
                    <td key={column.id} className={cn("px-5 py-4", column.className)}>
                      <Skeleton className="h-4 w-3/4 max-w-40" />
                    </td>
                  ))}
                </tr>
              ))
            : rows.map((row) => (
                <tr
                  key={getRowKey(row)}
                  className="border-b border-line transition-colors last:border-0 hover:bg-[#fafafa]"
                >
                  {columns.map((column) => (
                    <td
                      key={column.id}
                      className={cn("px-5 py-3.5 text-[13px] text-ink", column.className)}
                    >
                      {column.cell(row)}
                    </td>
                  ))}
                </tr>
              ))}
          {!isLoading && rows.length === 0 ? (
            <tr>
              <td colSpan={columns.length}>{emptyState}</td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </div>
  );
}
