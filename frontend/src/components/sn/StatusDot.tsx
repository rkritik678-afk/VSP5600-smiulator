import { classifyStatus, statusColorClass, statusDotClass, type StatusTone } from "@/lib/format";

interface StatusOrbProps {
  status?: string | null;
  tone?: StatusTone;
  label?: string;
  compact?: boolean;
}

export function StatusOrb({ status, tone, label, compact }: StatusOrbProps) {
  const display = label ?? status ?? "UNKNOWN";
  const resolvedTone = tone ?? classifyStatus(status);
  return (
    <span className={`inline-flex items-center gap-1.5 ${compact ? "text-[10px]" : "text-[11px]"} ${statusColorClass(resolvedTone)}`}>
      <span
        aria-hidden="true"
        className={`inline-block shrink-0 rounded-full border shadow-[inset_0_1px_1px_rgba(255,255,255,0.55)] ${
          compact ? "size-2.5" : "size-3"
        } ${statusDotClass(resolvedTone)}`}
      />
      <span className="font-medium leading-none">{display}</span>
    </span>
  );
}

export function StatusPill({ status, tone }: { status?: string | null; tone?: StatusTone }) {
  const display = status ?? "UNKNOWN";
  const resolved = tone ?? classifyStatus(status);
  const styles: Record<StatusTone, string> = {
    normal: "bg-[#e7f3e8] text-[#286430] border-[#a5cca9]",
    warning: "bg-[#fef4e5] text-[#9a4b06] border-[#e7be82]",
    critical: "bg-[#fdecec] text-[#9c1b1b] border-[#e1a5a5]",
    offline: "bg-[#eceef1] text-[#4c535d] border-[#c4c9d0]",
    info: "bg-[#e8f1fc] text-[#194e98] border-[#a3c1ea]",
    neutral: "bg-[#f0f2f4] text-[#4b5563] border-[#cfd4da]",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-[2px] border px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase leading-none ${styles[resolved]}`}
    >
      <span className={`size-1.5 rounded-full border ${statusDotClass(resolved)}`} />
      {display}
    </span>
  );
}
