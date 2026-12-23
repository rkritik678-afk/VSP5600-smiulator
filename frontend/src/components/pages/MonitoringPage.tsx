import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { BarChart3, Activity, AlertTriangle } from "lucide-react";
import {
  useAlertsQuery,
  useMonitoringQuery,
  useOverviewQuery,
  usePerformanceQuery,
  useSimsQuery,
  useStorageQuery,
} from "@/api/queries";
import { traineeApi } from "@/api/client";
import { eventRouter } from "@/api/events";
import type { AlertRecord, PerformanceSample, SimEventRecord, WsEventEnvelope } from "@/api/types";
import { formatBytesCompact, formatSimTime, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";

type MonTab = "HEALTH" | "ALERTS" | "SIMS" | "PERFORMANCE";

function MiniTrendChart({
  title,
  unit,
  series,
}: {
  title: string;
  unit: string;
  series: Array<{ label: string; color: string; values: number[] }>;
}) {
  const cleanVals = (vals: number[]) =>
    vals.map((v) => (typeof v === "number" && Number.isFinite(v) ? v : 0));
  const safeSeries = series.map((s) => ({ ...s, values: cleanVals(s.values) }));
  const allVals = safeSeries.flatMap((s) => s.values);
  const maxVal = Math.max(1, ...allVals);
  const w = 360;
  const h = 92;
  const padX = 8;
  const padY = 8;
  const plotW = w - padX * 2;
  const plotH = h - padY * 2;

  const toPoints = (vals: number[]) => {
    if (vals.length === 0) return "";
    if (vals.length === 1) {
      const y = padY + plotH - (vals[0] / maxVal) * plotH;
      return `${padX},${y.toFixed(1)} ${w - padX},${y.toFixed(1)}`;
    }
    return vals
      .map((v, i) => {
        const x = padX + (i / (vals.length - 1)) * plotW;
        const y = padY + plotH - (v / maxVal) * plotH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  };

  return (
    <div className="border border-[#b9bec5] bg-white p-2.5">
      <div className="flex items-center justify-between mb-1.5">
        <span className="text-[11px] font-semibold text-[#1e2024]">{title}</span>
        <span className="font-mono text-[10px] text-[#5b626c]">Max {maxVal.toFixed(maxVal < 10 ? 2 : 0)} {unit}</span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-24 bg-[#f7f8fa] border border-[#dcdfe4]">
        <line x1={padX} y1={padY + plotH * 0.5} x2={w - padX} y2={padY + plotH * 0.5} stroke="#e2e6eb" strokeDasharray="3 3" />
        {safeSeries.map((s) => (
          <polyline
            key={s.label}
            fill="none"
            stroke={s.color}
            strokeWidth={1.8}
            points={toPoints(s.values)}
          />
        ))}
      </svg>
      <div className="mt-1.5 flex flex-wrap gap-3 text-[10px] font-mono text-[#454b54]">
        {safeSeries.map((s) => {
          const last = s.values[s.values.length - 1] ?? 0;
          return (
            <span key={s.label} className="inline-flex items-center gap-1">
              <span className="inline-block w-2.5 h-1.5" style={{ backgroundColor: s.color }} />
              {s.label}: <strong>{last.toFixed(last < 10 && unit === "ms" ? 3 : last < 100 && unit !== "IOPS" ? 1 : 0)}</strong> {unit}
            </span>
          );
        })}
      </div>
    </div>
  );
}

export function MonitoringPage({ defaultTab = "HEALTH" }: { defaultTab?: MonTab }) {
  const qc = useQueryClient();
  const overview = useOverviewQuery();
  const mon = useMonitoringQuery();
  const perf = usePerformanceQuery();
  const alerts = useAlertsQuery();
  const sims = useSimsQuery();
  const storage = useStorageQuery();

  const [tab, setTab] = useState<MonTab>(defaultTab);
  const [liveEvents, setLiveEvents] = useState<WsEventEnvelope[]>(eventRouter.getRecentEvents());
  const [perfBusy, setPerfBusy] = useState(false);
  const [perfError, setPerfError] = useState<string | null>(null);

  const changeWorkload = async (profile: string) => {
    setPerfBusy(true);
    setPerfError(null);
    try {
      await traineeApi.post("/api/v1/trainee/performance/workload", { profile });
      await qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
      await qc.invalidateQueries({ queryKey: ["trainee", "audit"] });
    } catch (e) {
      setPerfError(e instanceof Error ? e.message : "Failed to update workload profile.");
    } finally {
      setPerfBusy(false);
    }
  };

  const sampleNow = async () => {
    setPerfBusy(true);
    setPerfError(null);
    try {
      await traineeApi.post("/api/v1/trainee/performance/sample", {});
      await qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
    } catch (e) {
      setPerfError(e instanceof Error ? e.message : "Failed to record performance sample.");
    } finally {
      setPerfBusy(false);
    }
  };

  useEffect(() => {
    setTab(defaultTab);
  }, [defaultTab]);

  useEffect(() => {
    return eventRouter.subscribeEvents((ev) => {
      setLiveEvents((prev) => [ev, ...prev].slice(0, 100));
    });
  }, []);

  if (mon.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Monitoring & Alerts" breadcrumbs={["VSP 5600", "Monitoring"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (mon.isError || !mon.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Monitoring & Alerts" breadcrumbs={["VSP 5600", "Monitoring"]} onRefresh={() => void mon.refetch()} />
        <StateMessage kind="error" onRetry={() => void mon.refetch()} />
      </div>
    );
  }

  const report = mon.data;
  const alertRows = alerts.data ?? [];
  const simRows = sims.data ?? [];

  const alertCols: GridColumn<AlertRecord>[] = [
    { key: "alert_id", header: "Alert ID", width: "92px", sortable: true, render: (r) => <span className="font-mono font-semibold">{r.alert_id}</span> },
    { key: "severity", header: "Severity", width: "92px", sortable: true, render: (r) => <StatusPill status={r.severity} /> },
    { key: "resource_type", header: "Resource Type", width: "120px", render: (r) => <span className="font-mono">{r.resource_type}</span> },
    { key: "resource_id", header: "Resource ID", width: "110px", render: (r) => <span className="font-mono">{r.resource_id}</span> },
    { key: "message", header: "Diagnostic Message", render: (r) => <span>{r.message}</span> },
    { key: "source_sim_code", header: "SIM Code", width: "100px", render: (r) => <span className="font-mono">{r.source_sim_code ?? "—"}</span> },
    { key: "triggered_at", header: "Sim Time", width: "96px", render: (r) => <span className="font-mono">{formatSimTime(r.triggered_at)}</span> },
  ];

  const simCols: GridColumn<SimEventRecord>[] = [
    { key: "simulation_time", header: "Sim Time", width: "96px", render: (r) => <span className="font-mono">{formatSimTime(Number(r.simulation_time ?? r.timestamp ?? 0))}</span> },
    { key: "event_type", header: "Event Type", width: "170px", sortable: true, render: (r) => <span className="font-mono font-semibold">{r.event_type ?? "—"}</span> },
    { key: "source_component", header: "Source", width: "110px", render: (r) => <span className="font-mono">{r.source_component ?? "—"}</span> },
    { key: "severity", header: "Severity", width: "90px", render: (r) => <StatusPill status={r.severity ?? "INFO"} /> },
    { key: "resource_id", header: "Resource", width: "110px", render: (r) => <span className="font-mono">{r.resource_id ?? "—"}</span> },
    { key: "message", header: "Message / Description", render: (r) => <span>{String(r.message ?? r.description ?? r.sim_code ?? "—")}</span> },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Monitoring & Performance"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Monitoring"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => {
          void mon.refetch();
          void alerts.refetch();
          void sims.refetch();
        }}
        refreshing={mon.isFetching}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-36">System Status</th>
              <td className="w-36"><StatusOrb status={report.system_status} /></td>
              <th className="w-36">Active Alerts</th>
              <td className="font-mono w-24">{report.active_alerts_count}</td>
              <th className="w-36">Recent Events</th>
              <td className="font-mono w-24">{report.recent_events_count}</td>
              <th className="w-36">Simulation Time</th>
              <td className="font-mono">{formatSimTime(report.simulation_time)}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <FolderTabs
        activeId={tab}
        onChange={(id) => setTab(id as MonTab)}
        tabs={[
          { id: "HEALTH", label: "Health Matrix" },
          { id: "ALERTS", label: "Active Alerts", count: alertRows.length },
          { id: "SIMS", label: "SIM / Event Log", count: simRows.length },
          { id: "PERFORMANCE", label: "Performance & Capacity" },
        ]}
      />

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2 overflow-y-auto sn-scrollbar">
        {tab === "HEALTH" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-2.5">
            {[report.hardware, report.storage, report.connectivity, report.replication].map((sub) => (
              <div key={sub.subsystem} className="border border-[#b9bec5] bg-white">
                <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white">
                  <span className="text-[11px] font-semibold">{sub.subsystem}</span>
                  <StatusPill status={sub.status} />
                </div>
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th>Total</th><td className="font-mono">{sub.total_resources}</td>
                      <th>Healthy</th><td className="font-mono text-[#2d6e35] font-semibold">{sub.healthy_resources}</td>
                      <th>Degraded</th><td className="font-mono text-[#a14a08]">{sub.degraded_resources}</td>
                      <th>Failed</th><td className="font-mono text-[#a81c1c]">{sub.failed_resources}</td>
                    </tr>
                  </tbody>
                </table>
                <div className="p-2.5 text-[11px]">
                  {sub.issues.length === 0 ? (
                    <span className="text-[#3a7a42] font-mono text-[10px]">No active issues reported.</span>
                  ) : (
                    <ul className="space-y-1 font-mono text-[10px] text-[#9c1b1b]">
                      {sub.issues.map((i, idx) => <li key={idx}>• {i}</li>)}
                    </ul>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === "ALERTS" && (
          <DataGrid
            data={alertRows}
            columns={alertCols}
            getRowId={(r) => r.alert_id}
            filterText={(r) => `${r.alert_id} ${r.severity} ${r.resource_type} ${r.resource_id} ${r.message}`}
            emptyText="No Active Alerts"
          />
        )}

        {tab === "SIMS" && (
          <div className="flex flex-1 min-h-0 flex-col gap-2">
            <DataGrid
              data={simRows}
              columns={simCols}
              getRowId={(r) =>
                String(
                  r.event_id ??
                    `${r.event_type ?? "evt"}-${r.source_component ?? "sys"}-${r.resource_id ?? ""}-${r.simulation_time ?? r.timestamp ?? 0}-${String(r.message ?? r.description ?? "").slice(0, 24)}`
                )
              }
              filterText={(r) => `${r.event_type ?? ""} ${r.source_component ?? ""} ${r.message ?? ""}`}
              emptyText="No backend SIM / Event Bus entries yet."
            />
            <div className="shrink-0 border border-[#b9bec5] bg-white">
              <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white text-[11px] font-semibold">
                <span>Live /ws/events Push Stream ({liveEvents.length})</span>
                <span className="font-mono text-[9px] text-[#b9e29c]">WebSocket v1</span>
              </div>
              <div className="max-h-36 overflow-y-auto sn-scrollbar font-mono text-[10px] divide-y divide-[#e6e9ec]">
                {liveEvents.length === 0 ? (
                  <div className="p-3 text-center text-[#8d949e]">Waiting for live events on /ws/events...</div>
                ) : (
                  liveEvents.map((ev, idx) => (
                    <div key={idx} className="px-2.5 py-1 flex items-center gap-3">
                      <span className="text-[#5b626c]">{formatSimTime(ev.timestamp)}</span>
                      <span className="font-semibold text-[#1f5fb8]">[{ev.topic}]</span>
                      <span>{ev.event_type}</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {tab === "PERFORMANCE" && (() => {
          const snap = perf.data;
          const cur: PerformanceSample | undefined = snap?.current;
          const hist: PerformanceSample[] = snap?.history ?? [];
          return (
            <div className="space-y-2.5">
              <div className="border border-[#c9b37e] bg-[#fdf9ef] p-2.5 text-[11px] text-[#594318] flex items-start gap-2">
                <BarChart3 className="size-4 text-[#8f6b32] shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold">
                    Deterministic Simulator Performance Model ({snap?.classification ?? "SIMULATOR_MODEL_ESTIMATE"})
                  </div>
                  <p className="text-[#6b5324] text-[10px] leading-relaxed">
                    {snap?.disclaimer ?? "Metrics are computed deterministically from CanonicalStateTree, active workload profile, and injected faults. Not physical hardware benchmark accuracy."}
                  </p>
                </div>
              </div>

              <div className="border border-[#b9bec5] bg-white p-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="font-semibold flex items-center gap-1 mr-1">
                  <Activity className="size-3.5 text-[#1f5fb8]" /> Workload Profile:
                </span>
                {(snap?.supported_profiles ?? ["IDLE", "READ_HEAVY", "WRITE_HEAVY", "MIXED", "HIGH_QUEUE"]).map((prof) => (
                  <button
                    key={prof}
                    type="button"
                    disabled={perfBusy}
                    onClick={() => void changeWorkload(prof)}
                    className={`sn-btn-light font-mono text-[10px] ${snap?.workload.profile === prof ? "!border-[#1f5fb8] !bg-[#dce9fa] font-semibold" : ""}`}
                  >
                    {prof}
                  </button>
                ))}
                <button
                  type="button"
                  disabled={perfBusy}
                  onClick={() => void sampleNow()}
                  className="sn-btn ml-auto text-[10px]"
                >
                  Record Sample ({hist.length}/{snap?.history_capacity ?? 240})
                </button>
              </div>
              {perfError && (
                <div className="border border-[#c98484] bg-[#fdf2f2] px-3 py-1.5 text-[11px] text-[#7c1d1d]">
                  Performance API Error: {perfError}
                </div>
              )}

              {cur && (
                <>
                  <div className="border border-[#b9bec5] bg-white">
                    <table className="sn-summary-table">
                      <tbody>
                        <tr>
                          <th>Read / Write / Total IOPS</th>
                          <td className="font-mono">{cur.read_iops.toFixed(0)} / {cur.write_iops.toFixed(0)} / <strong>{cur.total_iops.toFixed(0)}</strong></td>
                          <th>Throughput (MB/s)</th>
                          <td className="font-mono">{cur.read_throughput_mbps.toFixed(1)}R / {cur.write_throughput_mbps.toFixed(1)}W / <strong>{cur.total_throughput_mbps.toFixed(1)}</strong></td>
                          <th>Avg Latency</th>
                          <td className="font-mono"><strong>{cur.avg_latency_ms.toFixed(3)} ms</strong></td>
                        </tr>
                        <tr>
                          <th>Cache Utilization</th>
                          <td className="font-mono">{cur.cache_utilization_pct.toFixed(1)}%</td>
                          <th>Pool Utilization</th>
                          <td className="font-mono">{cur.pool_utilization_pct.toFixed(2)}%</td>
                          <th>Queue Depth / Ports</th>
                          <td className="font-mono">QD {cur.active_queue_depth} · {cur.online_ports} online · {cur.mapped_luns} LUNs</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  {cur.degradation_factors.length > 0 && (
                    <div className="border border-[#e0a7a7] bg-[#fdf2f2] px-3 py-2 text-[10px] text-[#8c1d1d] flex items-start gap-2">
                      <AlertTriangle className="size-3.5 shrink-0 mt-0.5" />
                      <div>
                        <span className="font-semibold">Active Performance Factors: </span>
                        {cur.degradation_factors.join(" | ")}
                      </div>
                    </div>
                  )}

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-2.5">
                    <MiniTrendChart
                      title="IOPS Time Series"
                      unit="IOPS"
                      series={[
                        { label: "Total", color: "#1f5fb8", values: hist.map((x) => x.total_iops) },
                        { label: "Read", color: "#3a8f46", values: hist.map((x) => x.read_iops) },
                        { label: "Write", color: "#d97706", values: hist.map((x) => x.write_iops) },
                      ]}
                    />
                    <MiniTrendChart
                      title="Throughput Time Series"
                      unit="MB/s"
                      series={[
                        { label: "Total", color: "#1f5fb8", values: hist.map((x) => x.total_throughput_mbps) },
                        { label: "Read", color: "#3a8f46", values: hist.map((x) => x.read_throughput_mbps) },
                        { label: "Write", color: "#d97706", values: hist.map((x) => x.write_throughput_mbps) },
                      ]}
                    />
                    <MiniTrendChart
                      title="Average Latency"
                      unit="ms"
                      series={[
                        { label: "Latency", color: "#b91c1c", values: hist.map((x) => x.avg_latency_ms) },
                      ]}
                    />
                    <MiniTrendChart
                      title="Cache & Pool Utilization"
                      unit="%"
                      series={[
                        { label: "Cache", color: "#7c3aed", values: hist.map((x) => x.cache_utilization_pct) },
                        { label: "Pool", color: "#0f766e", values: hist.map((x) => x.pool_utilization_pct) },
                      ]}
                    />
                  </div>
                </>
              )}

              <div className="border border-[#b9bec5] bg-white p-3">
                <div className="text-[12px] font-semibold border-b border-[#dcdfe4] pb-1.5 mb-3">
                  Authoritative Pool Capacity Utilization
                </div>
                <div className="space-y-2.5">
                  {(storage.data?.pools ?? []).length === 0 ? (
                    <div className="text-[#8d949e] text-[11px]">No pools configured.</div>
                  ) : (
                    (storage.data?.pools ?? []).map((p) => {
                      const pct = Number(p.usage_rate ?? 0);
                      return (
                        <div key={p.pool_id} className="space-y-1">
                          <div className="flex justify-between font-mono text-[11px]">
                            <span className="font-semibold">{p.pool_name} (Pool {p.pool_id} · {p.pool_type})</span>
                            <span>
                              {formatBytesCompact(p.used_capacity_bytes)} / {formatBytesCompact(p.total_capacity_bytes)} ({pct.toFixed(2)}%)
                            </span>
                          </div>
                          <div className="h-3.5 w-full bg-[#e5e8eb] border border-[#b7bdc6] relative overflow-hidden">
                            <div
                              className={`h-full ${pct >= p.depletion_threshold ? "bg-[#b91c1c]" : pct >= p.warning_threshold ? "bg-[#d97706]" : "bg-[#5a9e41]"}`}
                              style={{ width: `${Math.min(100, pct)}%` }}
                            />
                            <div
                              className="absolute top-0 bottom-0 border-l border-dashed border-[#a14a08]"
                              style={{ left: `${p.warning_threshold}%` }}
                              title={`Warning threshold: ${p.warning_threshold}%`}
                            />
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          );
        })()}
      </div>
    </div>
  );
}
