import { useState, type ReactNode } from "react";
import { RefreshCw, HelpCircle, ChevronUp, ChevronDown } from "lucide-react";
import { useConsole } from "@/state/console-context";

interface SectionHeaderProps {
  title: string;
  breadcrumbs: string[];
  lastUpdated?: string;
  onRefresh?: () => void;
  refreshing?: boolean;
  rightSlot?: ReactNode;
}

export function SectionHeader({
  title,
  breadcrumbs,
  lastUpdated,
  onRefresh,
  refreshing,
  rightSlot,
}: SectionHeaderProps) {
  const { setHelpOpen } = useConsole();
  return (
    <div className="shrink-0">
      {/* Dark Section Title Bar matching HDvM-SN */}
      <div className="sn-title-bar flex h-7 items-center justify-between px-3 text-white border-b border-[#25282c]">
        <h1 className="text-[13px] font-semibold tracking-tight leading-none">{title}</h1>
        <div className="flex items-center gap-2 text-[10px] text-[#d6dade]">
          {rightSlot}
          {lastUpdated && <span className="font-mono hidden sm:inline">Last Updated : {lastUpdated}</span>}
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              className="sn-btn-header h-[20px] px-1.5"
              title="Refresh data from backend"
            >
              <RefreshCw className={`size-3 ${refreshing ? "animate-spin" : ""}`} />
            </button>
          )}
          <button
            type="button"
            onClick={() => setHelpOpen(true)}
            className="sn-btn-header h-[20px] px-1.5"
            title="Simulator documentation & help"
          >
            <HelpCircle className="size-3" />
          </button>
        </div>
      </div>

      {/* Breadcrumb strip with signature green underline matching ref_01..ref_10 */}
      <div className="flex items-center gap-1.5 bg-[#313438] px-3 py-1 text-[11px] text-[#e5e8ec] border-b-2 border-[#6db33f]">
        {breadcrumbs.map((crumb, i) => (
          <span key={`${crumb}-${i}`} className="inline-flex items-center gap-1.5">
            {i > 0 && <span className="text-[#9aa2ae]">&gt;</span>}
            <span className={i === breadcrumbs.length - 1 ? "font-semibold text-white" : "text-[#c8ced6]"}>
              {crumb}
            </span>
          </span>
        ))}
      </div>
    </div>
  );
}

interface SummaryPanelProps {
  children: ReactNode;
  defaultOpen?: boolean;
}

export function SummaryPanel({ children, defaultOpen = true }: SummaryPanelProps) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="shrink-0 border-b border-[#b9bec5] bg-[#e5e8eb]">
      {open && <div className="p-2">{children}</div>}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex h-3.5 w-full items-center justify-center bg-[#d7dce1] hover:bg-[#c8cfd6] border-t border-[#c1c6cd] text-[#454b54] cursor-pointer"
        title={open ? "Collapse summary" : "Expand summary"}
      >
        {open ? <ChevronUp className="size-3" /> : <ChevronDown className="size-3" />}
      </button>
    </div>
  );
}

export interface FolderTabItem {
  id: string;
  label: string;
  count?: number;
}

export function FolderTabs({
  tabs,
  activeId,
  onChange,
}: {
  tabs: FolderTabItem[];
  activeId: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="sn-tab-strip flex items-end gap-0.5 px-2 pt-1.5 border-b border-[#b9bec5] shrink-0 overflow-x-auto">
      {tabs.map((tab) => {
        const active = tab.id === activeId;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            className={`px-3 py-1 text-[11px] rounded-t-[2px] border border-b-0 whitespace-nowrap cursor-pointer transition-colors ${
              active
                ? "bg-[#e9ecef] text-[#1e2024] font-semibold border-[#b9bec5] relative top-[1px] pb-[5px]"
                : "bg-[#4a4e54] text-[#e1e5ea] border-[#2e3136] hover:bg-[#585c63]"
            }`}
          >
            {tab.label}
            {tab.count !== undefined && (
              <span
                className={`ml-1.5 font-mono text-[10px] ${
                  active ? "text-[#1f5fb8]" : "text-[#c4cbd4]"
                }`}
              >
                ({tab.count})
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function StateMessage({
  kind,
  message,
  onRetry,
}: {
  kind: "loading" | "error" | "empty";
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3 p-10 bg-white border border-[#c5c9cf] text-center">
      {kind === "loading" && (
        <>
          <div className="size-5 rounded-full border-2 border-[#c5c9cf] border-t-[#1f5fb8] animate-spin" />
          <p className="text-[12px] text-[#4d545e]">{message || "Querying VSP 5600 backend..."}</p>
        </>
      )}
      {kind === "error" && (
        <>
          <p className="text-[13px] font-semibold text-[#9c1b1b]">Backend Unavailable</p>
          <p className="max-w-md text-[11px] text-[#5b626c]">
            {message || "Could not reach the authoritative VSP 5600 backend API. Ensure FastAPI is running on port 8000."}
          </p>
          {onRetry && (
            <button type="button" onClick={onRetry} className="sn-btn sn-btn-primary">
              Retry Connection
            </button>
          )}
        </>
      )}
      {kind === "empty" && (
        <p className="text-[14px] text-[#8d949e]">{message || "No Data"}</p>
      )}
    </div>
  );
}
