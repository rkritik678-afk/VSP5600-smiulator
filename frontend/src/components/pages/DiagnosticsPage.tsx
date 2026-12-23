import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { apiConfig } from "@/api/config";
import { eventRouter } from "@/api/events";
import { SectionHeader } from "@/components/sn/SectionLayout";
import { StatusPill } from "@/components/sn/StatusDot";
import { nowTimeLabel } from "@/lib/format";

interface ProbeResult {
  name: string;
  endpoint: string;
  status: string;
  latencyMs: number | null;
  detail: string;
}

const ENDPOINTS = [
  { name: "Trainee Overview", path: "/api/v1/trainee/overview" },
  { name: "Hardware Tree", path: "/api/v1/trainee/hardware" },
  { name: "Storage Topology", path: "/api/v1/trainee/storage" },
  { name: "Ports Inventory", path: "/api/v1/trainee/ports" },
  { name: "Host Groups", path: "/api/v1/trainee/hosts" },
  { name: "Monitoring Health", path: "/api/v1/trainee/monitoring" },
  { name: "ShadowImage REST", path: `/v1/objects/storages/${apiConfig.storageDeviceId}/local-copypairs` },
  { name: "Remote Copy REST", path: `/v1/objects/storages/${apiConfig.storageDeviceId}/remote-mirror-copypairs` },
  { name: "Sim Clock", path: "/sim/v1/clock" },
  { name: "Fault Engine", path: "/sim/v1/faults" },
  { name: "Scenarios Registry", path: "/sim/v1/scenarios" },
];

export function DiagnosticsPage() {
  const [results, setResults] = useState<ProbeResult[]>([]);
  const [running, setRunning] = useState(false);

  const runProbe = async () => {
    setRunning(true);
    const out: ProbeResult[] = [];
    for (const ep of ENDPOINTS) {
      const start = performance.now();
      try {
        const res = await fetch(ep.path);
        const ms = Math.round(performance.now() - start);
        const text = await res.text();
        out.push({
          name: ep.name,
          endpoint: ep.path,
          status: res.ok ? `OK (${res.status})` : `ERROR (${res.status})`,
          latencyMs: ms,
          detail: text.slice(0, 90),
        });
      } catch (e) {
        out.push({
          name: ep.name,
          endpoint: ep.path,
          status: "UNREACHABLE",
          latencyMs: null,
          detail: e instanceof Error ? e.message : String(e),
        });
      }
    }
    setResults(out);
    setRunning(false);
  };

  useEffect(() => {
    void runProbe();
  }, []);

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="API & Connection Diagnostics"
        breadcrumbs={["VSP 5600", "Administration", "Diagnostics"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void runProbe()}
        refreshing={running}
      />

      <div className="flex-1 overflow-y-auto sn-scrollbar p-2.5 space-y-3">
        <div className="border border-[#b9bec5] bg-white p-3 grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px] font-mono">
          <div><strong>Events WS:</strong> {apiConfig.wsEventsUrl} ({eventRouter.getStatus()})</div>
          <div><strong>CCI WS:</strong> {apiConfig.wsCciUrl}</div>
          <div className="flex sm:justify-end">
            <button type="button" onClick={() => eventRouter.forceReconnect()} className="sn-btn-light">
              <RefreshCw className="size-3" /> Reconnect WebSocket
            </button>
          </div>
        </div>

        <div className="border border-[#b9bec5] bg-white">
          <div className="sn-title-bar flex h-6 items-center px-2.5 text-white text-[11px] font-semibold">
            Backend Endpoint Verification
          </div>
          <table className="sn-table">
            <thead>
              <tr>
                <th className="w-44">Service</th>
                <th className="w-72">Endpoint</th>
                <th className="w-28">Status</th>
                <th className="w-20 text-right">Latency</th>
                <th>Response Preview</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r) => (
                <tr key={r.endpoint}>
                  <td className="font-semibold">{r.name}</td>
                  <td className="font-mono text-[10px]">{r.endpoint}</td>
                  <td>
                    <StatusPill
                      status={r.status}
                      tone={r.status.startsWith("OK") ? "normal" : "critical"}
                    />
                  </td>
                  <td className="text-right font-mono">{r.latencyMs !== null ? `${r.latencyMs} ms` : "—"}</td>
                  <td className="font-mono text-[10px] text-[#5b626c] truncate max-w-[340px]">{r.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
