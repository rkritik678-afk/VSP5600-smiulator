import { useEffect, useState } from "react";
import { eventRouter } from "@/api/events";
import { useClockQuery, useFaultsQuery, useOverviewQuery } from "@/api/queries";
import { formatSimTime, classifyStatus, statusDotClass } from "@/lib/format";
import type { WsConnectionStatus } from "@/api/types";

export function StatusBar() {
  const [wsStatus, setWsStatus] = useState<WsConnectionStatus>(eventRouter.getStatus());
  const clock = useClockQuery();
  const overview = useOverviewQuery();
  const faults = useFaultsQuery(true);

  useEffect(() => eventRouter.subscribeStatus(setWsStatus), []);

  const wsTone =
    wsStatus === "CONNECTED"
      ? "normal"
      : wsStatus === "CONNECTING" || wsStatus === "RESYNCHRONIZING"
        ? "warning"
        : "critical";

  const arrayTone = classifyStatus(overview.data?.overall_status ?? (overview.isError ? "DISCONNECTED" : "UNKNOWN"));

  return (
    <footer className="flex h-[22px] shrink-0 items-center justify-between border-t border-[#9fa6b0] bg-[#dfe3e7] px-2.5 text-[10px] text-[#2e333a] select-none font-mono">
      <div className="flex items-center gap-3 min-w-0 truncate">
        <span className="inline-flex items-center gap-1.5">
          <span className={`size-2 rounded-full border ${statusDotClass(wsTone)}`} />
          <span>Events WS: {wsStatus}</span>
        </span>
        <span className="text-[#9aa2ae]">|</span>
        <span className="inline-flex items-center gap-1.5">
          <span className={`size-2 rounded-full border ${statusDotClass(arrayTone)}`} />
          <span>Array: {overview.isError ? "UNREACHABLE" : overview.data?.overall_status ?? "INIT"}</span>
        </span>
        <span className="hidden sm:inline text-[#9aa2ae]">|</span>
        <span className="hidden sm:inline">
          Clock: {clock.data ? `${formatSimTime(clock.data.current_time)} (step ${clock.data.step_count})` : "—"}
        </span>
      </div>

      <div className="flex items-center gap-3 shrink-0">
        <span>Active Alerts: {overview.data?.active_alerts ?? 0}</span>
        <span className="hidden md:inline text-[#9aa2ae]">|</span>
        <span className="hidden md:inline">Active Faults: {faults.data?.length ?? 0}</span>
        <span className="hidden lg:inline text-[#9aa2ae]">|</span>
        <span className="hidden lg:inline text-[#5b626c]">Authoritative CanonicalStateTree</span>
      </div>
    </footer>
  );
}
