import { useMemo, useState, type ReactNode } from "react";
import {
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  Filter,
  ArrowUp,
  ArrowDown,
} from "lucide-react";

export interface GridColumn<T> {
  key: string;
  header: string;
  width?: string;
  align?: "left" | "center" | "right";
  sortable?: boolean;
  sortValue?: (row: T) => string | number | null | undefined;
  render: (row: T, selected: boolean) => ReactNode;
}

interface DataGridProps<T> {
  data: T[];
  columns: GridColumn<T>[];
  getRowId: (row: T) => string;
  toolbar?: ReactNode;
  selectable?: boolean;
  selectedIds?: string[];
  onSelectionChange?: (ids: string[]) => void;
  onRowClick?: (row: T) => void;
  activeRowId?: string | null;
  filterText?: (row: T) => string;
  pageSize?: number;
  emptyText?: string;
  maxHeightClass?: string;
}

export function DataGrid<T>({
  data,
  columns,
  getRowId,
  toolbar,
  selectable = false,
  selectedIds = [],
  onSelectionChange,
  onRowClick,
  activeRowId,
  filterText,
  pageSize = 25,
  emptyText = "No Data",
  maxHeightClass = "min-h-[260px]",
}: DataGridProps<T>) {
  const [filterOpen, setFilterOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q || !filterOpen) return data;
    return data.filter((row) => {
      if (filterText) return filterText(row).toLowerCase().includes(q);
      return JSON.stringify(row).toLowerCase().includes(q);
    });
  }, [data, query, filterOpen, filterText]);

  const sorted = useMemo(() => {
    if (!sortKey) return filtered;
    const col = columns.find((c) => c.key === sortKey);
    if (!col) return filtered;
    return [...filtered].sort((a, b) => {
      const av = col.sortValue
        ? col.sortValue(a)
        : ((a as Record<string, unknown>)[sortKey] as string | number | null | undefined);
      const bv = col.sortValue
        ? col.sortValue(b)
        : ((b as Record<string, unknown>)[sortKey] as string | number | null | undefined);
      if (av === bv) return 0;
      if (av === null || av === undefined) return 1;
      if (bv === null || bv === undefined) return -1;
      if (typeof av === "number" && typeof bv === "number") {
        return sortDir === "asc" ? av - bv : bv - av;
      }
      const cmp = String(av).localeCompare(String(bv), undefined, { numeric: true });
      return sortDir === "asc" ? cmp : -cmp;
    });
  }, [filtered, sortKey, sortDir, columns]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const curPage = Math.min(page, totalPages);
  const paged = useMemo(() => {
    const start = (curPage - 1) * pageSize;
    return sorted.slice(start, start + pageSize);
  }, [sorted, curPage, pageSize]);

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds]);
  const allPageSelected = paged.length > 0 && paged.every((r) => selectedSet.has(getRowId(r)));

  const toggleAllPage = () => {
    if (!onSelectionChange) return;
    if (allPageSelected) {
      const idsToRemove = new Set(paged.map(getRowId));
      onSelectionChange(selectedIds.filter((id) => !idsToRemove.has(id)));
    } else {
      const next = new Set(selectedIds);
      paged.forEach((r) => next.add(getRowId(r)));
      onSelectionChange(Array.from(next));
    }
  };

  const toggleAllPages = () => {
    if (!onSelectionChange) return;
    if (selectedIds.length === sorted.length && sorted.length > 0) {
      onSelectionChange([]);
    } else {
      onSelectionChange(sorted.map(getRowId));
    }
  };

  const toggleRow = (id: string) => {
    if (!onSelectionChange) return;
    if (selectedSet.has(id)) {
      onSelectionChange(selectedIds.filter((x) => x !== id));
    } else {
      onSelectionChange([...selectedIds, id]);
    }
  };

  const handleSort = (col: GridColumn<T>) => {
    if (!col.sortable) return;
    if (sortKey === col.key) {
      if (sortDir === "asc") setSortDir("desc");
      else setSortKey(null);
    } else {
      setSortKey(col.key);
      setSortDir("asc");
    }
  };

  return (
    <div className="flex flex-col flex-1 min-h-0 border border-[#b9bec5] bg-white">
      {/* Primary Action Toolbar */}
      {(toolbar || selectable) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#c5c9cf] bg-[#e9ecef] px-2 py-1.5">
          <div className="flex flex-wrap items-center gap-1.5">{toolbar}</div>
          <div className="ml-auto font-mono text-[11px] text-[#3a3f46]">
            {selectable ? `Selected: ${selectedIds.length} of ${sorted.length}` : `Rows: ${sorted.length}`}
          </div>
        </div>
      )}

      {/* Filter & Pagination Sub-bar matching HDvM-SN references */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#c5c9cf] bg-[#f4f5f7] px-2 py-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-[11px] text-[#3c4148]">
            <Filter className="size-3 text-[#5b626c]" />
            Filter
          </span>
          <button
            type="button"
            onClick={() => {
              setFilterOpen(true);
              setPage(1);
            }}
            className={`h-[19px] px-2 text-[10px] font-semibold border cursor-pointer ${
              filterOpen
                ? "bg-[#2b6fd3] text-white border-[#1b4e9c]"
                : "bg-[#f2f4f6] text-[#3b4047] border-[#a8aeb6] hover:bg-[#e3e7ec]"
            }`}
          >
            ON
          </button>
          <button
            type="button"
            onClick={() => {
              setFilterOpen(false);
              setQuery("");
              setPage(1);
            }}
            className={`h-[19px] px-2 text-[10px] font-semibold border cursor-pointer ${
              !filterOpen
                ? "bg-[#2b6fd3] text-white border-[#1b4e9c]"
                : "bg-[#f2f4f6] text-[#3b4047] border-[#a8aeb6] hover:bg-[#e3e7ec]"
            }`}
          >
            OFF
          </button>
          {filterOpen && (
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Filter rows by ID, name, status..."
              className="sn-input h-[20px] w-48 text-[11px]"
              autoFocus
            />
          )}
          {selectable && (
            <button type="button" onClick={toggleAllPages} className="sn-btn-light h-[20px] text-[10px] ml-1">
              {selectedIds.length === sorted.length && sorted.length > 0 ? "Clear All" : "Select All Pages"}
            </button>
          )}
        </div>

        <div className="flex items-center gap-1 text-[11px] text-[#3a3f46]">
          <button
            type="button"
            className="sn-btn-light h-[20px] px-1"
            disabled={curPage <= 1}
            onClick={() => setPage(1)}
            title="First page"
          >
            <ChevronsLeft className="size-3" />
          </button>
          <button
            type="button"
            className="sn-btn-light h-[20px] px-1"
            disabled={curPage <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            title="Previous page"
          >
            <ChevronLeft className="size-3" />
          </button>
          <span className="inline-flex items-center gap-1 px-1 font-mono text-[11px]">
            <input
              type="number"
              min={1}
              max={totalPages}
              value={curPage}
              onChange={(e) => {
                const v = Number(e.target.value);
                if (!Number.isNaN(v)) setPage(Math.min(Math.max(1, v), totalPages));
              }}
              className="sn-input h-[20px] w-10 text-center font-mono text-[11px] px-1"
            />
            <span>/ {totalPages}</span>
          </span>
          <button
            type="button"
            className="sn-btn-light h-[20px] px-1"
            disabled={curPage >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            title="Next page"
          >
            <ChevronRight className="size-3" />
          </button>
          <button
            type="button"
            className="sn-btn-light h-[20px] px-1"
            disabled={curPage >= totalPages}
            onClick={() => setPage(totalPages)}
            title="Last page"
          >
            <ChevronsRight className="size-3" />
          </button>
        </div>
      </div>

      {/* Scrollable Table Surface */}
      <div className={`flex-1 overflow-auto sn-scrollbar bg-white relative ${maxHeightClass}`}>
        <table className="sn-table">
          <thead>
            <tr>
              {selectable && (
                <th className="w-8 text-center">
                  <input
                    type="checkbox"
                    checked={allPageSelected}
                    onChange={toggleAllPage}
                    aria-label="Select page rows"
                    className="cursor-pointer align-middle"
                  />
                </th>
              )}
              {columns.map((col) => (
                <th
                  key={col.key}
                  style={col.width ? { width: col.width } : undefined}
                  onClick={() => handleSort(col)}
                  className={`${col.sortable ? "cursor-pointer hover:bg-[#d8dde4]" : ""} ${
                    col.align === "right" ? "text-right" : col.align === "center" ? "text-center" : "text-left"
                  }`}
                >
                  <span className="inline-flex items-center gap-1">
                    {col.header}
                    {col.sortable && sortKey === col.key && (
                      sortDir === "asc" ? <ArrowUp className="size-2.5 text-[#1f5fb8]" /> : <ArrowDown className="size-2.5 text-[#1f5fb8]" />
                    )}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {paged.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length + (selectable ? 1 : 0)}
                  className="text-center !py-16 !text-[15px] !text-[#8d949e] !border-b-0 !border-r-0 hover:!bg-white"
                >
                  {emptyText}
                </td>
              </tr>
            ) : (
              paged.map((row) => {
                const id = getRowId(row);
                const isSelected = activeRowId ? activeRowId === id : selectedSet.has(id);
                return (
                  <tr
                    key={id}
                    className={`${isSelected ? "sn-row-selected" : ""} ${onRowClick ? "cursor-pointer" : ""}`}
                    onClick={() => onRowClick?.(row)}
                  >
                    {selectable && (
                      <td
                        className="w-8 text-center"
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleRow(id);
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={selectedSet.has(id)}
                          onChange={() => {}}
                          aria-label={`Select row ${id}`}
                          className="cursor-pointer align-middle"
                        />
                      </td>
                    )}
                    {columns.map((col) => (
                      <td
                        key={col.key}
                        className={
                          col.align === "right" ? "text-right" : col.align === "center" ? "text-center" : "text-left"
                        }
                      >
                        {col.render(row, isSelected)}
                      </td>
                    ))}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
