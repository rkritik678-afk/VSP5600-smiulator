import { AlertTriangle, X } from "lucide-react";
import type { BackendErrorInfo } from "@/api/types";

interface ErrorPanelProps {
  error: BackendErrorInfo | string | null;
  onDismiss?: () => void;
  title?: string;
}

export function ErrorPanel({ error, onDismiss, title = "Operation Error" }: ErrorPanelProps) {
  if (!error) return null;
  const info: BackendErrorInfo =
    typeof error === "string" ? { status: 0, message: error } : error;

  return (
    <div
      role="alert"
      className="border border-[#c98484] bg-[#fdf2f2] text-[#5e1818] text-[11px]"
    >
      <div className="flex items-center justify-between border-b border-[#e5baba] bg-[#f8e1e1] px-2.5 py-1">
        <div className="flex items-center gap-1.5 font-semibold">
          <AlertTriangle className="size-3.5 text-[#b91c1c]" />
          <span>{title}</span>
          {info.status > 0 && (
            <span className="font-mono text-[10px] px-1 py-0 bg-white border border-[#d6a3a3]">
              HTTP {info.status}
            </span>
          )}
          {info.errorType && (
            <span className="font-mono text-[10px] px-1 py-0 bg-white border border-[#d6a3a3]">
              {info.errorType}
            </span>
          )}
        </div>
        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            className="text-[#7c2d2d] hover:text-[#3b0c0c] cursor-pointer"
            aria-label="Dismiss error"
          >
            <X className="size-3.5" />
          </button>
        )}
      </div>
      <div className="px-2.5 py-2 space-y-1">
        <p className="font-medium leading-snug">{info.message}</p>
        {(info.ssb1 || info.ssb2 || info.detailCode || info.resource || info.operation) && (
          <div className="flex flex-wrap gap-x-4 gap-y-1 pt-1 font-mono text-[10px] text-[#7a2828]">
            {info.ssb1 && <span>SSB1={info.ssb1}</span>}
            {info.ssb2 && <span>SSB2={info.ssb2}</span>}
            {info.detailCode && <span>DetailCode={info.detailCode}</span>}
            {info.operation && <span>Op={info.operation}</span>}
            {info.resource && <span>Resource={info.resource}</span>}
          </div>
        )}
      </div>
    </div>
  );
}
