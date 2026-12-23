import { useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  HardDrive,
  Sparkles,
  Layers,
  Server,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import {
  useAlertsQuery,
  useArrayInfoQuery,
  useFaultsQuery,
  useHardwareQuery,
  useMonitoringQuery,
  useOverviewQuery,
  usePortsQuery,
  useRemotePairsQuery,
  useSiPairsQuery,
  useSnapshotsQuery,
  useStorageQuery,
} from "@/api/queries";
import { traineeApi } from "@/api/client";
import { formatBytes, formatBytesCompact, formatSimTime, nowTimeLabel } from "@/lib/format";
import { SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

const DRIVE_COLORS: Record<string, string> = {
  NVME_SSD: "#3c6cb0",
  "NVME-SSD": "#3c6cb0",
  NVME: "#3c6cb0",
  SAS_SSD: "#5a9a58",
  "SAS-SSD": "#5a9a58",
  SSD: "#5a9a58",
  SAS_HDD: "#b5526f",
  "SAS-HDD": "#b5526f",
  HDD: "#b5526f",
  FMD: "#d49b38",
  UNKNOWN: "#8c939e",
};

export function OverviewPage() {
  const qc = useQueryClient();
  const { navigate, recordTask, pushToast, tasks } = useConsole();

  const overview = useOverviewQuery();
  const arrayInfo = useArrayInfoQuery();
  const storage = useStorageQuery();
  const hardware = useHardwareQuery();
  const ports = usePortsQuery();
  const monitoring = useMonitoringQuery();
  const alerts = useAlertsQuery();
  const faults = useFaultsQuery(true);
  const siPairs = useSiPairsQuery();
  const tiSnaps = useSnapshotsQuery();
  const remotePairs = useRemotePairsQuery();

  const [loadingLab, setLoadingLab] = useState(false);

  const metrics = useMemo(() => {
    const pools = storage.data?.pools ?? [];
    const pgs = storage.data?.parity_groups ?? [];
    const ldevs = storage.data?.ldevs ?? [];

    const totalPoolBytes = pools.reduce((acc, p) => acc + (p.total_capacity_bytes || 0), 0);
    const usedPoolBytes = pools.reduce((acc, p) => acc + (p.used_capacity_bytes || 0), 0);
    const freePoolBytes = Math.max(0, totalPoolBytes - usedPoolBytes);
    const poolPct = totalPoolBytes > 0 ? (usedPoolBytes / totalPoolBytes) * 100 : 0;

    const totalPgRaw = pgs.reduce((acc, g) => acc + (g.total_capacity_bytes || 0), 0);
    const availPgBytes = pgs.reduce((acc, g) => acc + (g.available_capacity_bytes || 0), 0);
    const usedPgBytes = Math.max(0, totalPgRaw - availPgBytes);
    const pgPct = totalPgRaw > 0 ? (usedPgBytes / totalPgRaw) * 100 : 0;

    const definedLdevBytes = ldevs.reduce((acc, l) => acc + (l.capacity_bytes || 0), 0);
    const normalLdevs = ldevs.filter((l) => l.status === "NML").length;
    const blockedLdevs = ldevs.filter((l) => l.status !== "NML").length;

    const driveComps = (hardware.data?.components ?? []).filter((c) => c.component_type === "DRIVE");
    const byFamily: Record<string, { total: number; healthy: number; failed: number; rawBytes: number }> = {};
    for (const d of driveComps) {
      const fam = String(d.details?.family ?? "UNKNOWN").toUpperCase();
      if (!byFamily[fam]) byFamily[fam] = { total: 0, healthy: 0, failed: 0, rawBytes: 0 };
      byFamily[fam].total += 1;
      byFamily[fam].rawBytes += Number(d.details?.capacity_bytes ?? 0);
      if (d.status === "NORMAL") byFamily[fam].healthy += 1;
      else byFamily[fam].failed += 1;
    }
    const totalRawDriveBytes = Object.values(byFamily).reduce((a, b) => a + b.rawBytes, 0);

    const onlinePorts = (ports.data ?? []).filter((p) => p.status === "NORMAL" || p.status === "ONLINE").length;

    return {
      totalPoolBytes,
      usedPoolBytes,
      freePoolBytes,
      poolPct,
      totalPgRaw,
      availPgBytes,
      usedPgBytes,
      pgPct,
      definedLdevBytes,
      normalLdevs,
      blockedLdevs,
      driveTotal: driveComps.length,
      byFamily,
      totalRawDriveBytes,
      onlinePorts,
      totalPorts: ports.data?.length ?? 0,
    };
  }, [storage.data, hardware.data, ports.data]);

  const handleRefreshAll = () => {
    void qc.invalidateQueries();
  };

  const handleLoadLab = async () => {
    setLoadingLab(true);
    try {
      const res = await traineeApi.post<{ success: boolean; message: string }>("/api/v1/trainee/load-lab", {});
      recordTask({
        interface: "TRAINEE",
        operation: "Load Practice Lab",
        target: `${overview.data?.model ?? "VSP 5600"}`,
        status: res.success ? "Completed" : "Failed",
        message: res.message,
      });
      await qc.invalidateQueries();
      pushToast("success", "Practice Lab Loaded", res.message);
    } catch (err) {
      const info = toBackendErrorInfo(err);
      pushToast("error", "Practice Lab Error", info.message);
    } finally {
      setLoadingLab(false);
    }
  };

  if (overview.isLoading && !overview.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Storage System" breadcrumbs={["VSP 5600", "System Overview"]} />
        <StateMessage kind="loading" message="Connecting to VSP 5600 backend API..." />
      </div>
    );
  }

  if (overview.isError) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Storage System" breadcrumbs={["VSP 5600", "System Overview"]} onRefresh={handleRefreshAll} />
        <StateMessage kind="error" onRetry={handleRefreshAll} />
      </div>
    );
  }

  const ov = overview.data!;
  const info = arrayInfo.data;
  const mon = monitoring.data;
  const activeAlerts = alerts.data ?? [];
  const capAlerts = activeAlerts.filter((a) => a.resource_type?.includes("POOL") || a.resource_type?.includes("STORAGE")).length;
  const replAlerts = activeAlerts.filter((a) => a.resource_type?.includes("PAIR") || a.resource_type?.includes("QUORUM") || a.resource_type?.includes("JOURNAL")).length;
  const hwAlerts = (mon?.hardware.failed_resources ?? 0) + (mon?.hardware.degraded_resources ?? 0);
  const failedTasks = tasks.filter((t) => t.status === "Failed").length;
  const totalPairs = (siPairs.data?.length ?? 0) + (tiSnaps.data?.length ?? 0) + (remotePairs.data?.length ?? 0);

  // Donut segments for Internal Drive Summary (matching ref_08.jpg!)
  const familyEntries = Object.entries(metrics.byFamily);
  const donutRadius = 46;
  const donutCirc = 2 * Math.PI * donutRadius;
  let runningOffset = 0;

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title={`${ov.model} (S/N:${ov.serial})`}
        breadcrumbs={[`${ov.model} (S/N:${ov.serial})`, "System Overview"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={handleRefreshAll}
        refreshing={overview.isFetching}
        rightSlot={
          <button
            type="button"
            disabled={loadingLab}
            onClick={() => void handleLoadLab()}
            className="sn-btn-header !border-[#6db33f]/70 !text-[#c9f0a8]"
          >
            <Sparkles className="size-3" />
            {loadingLab ? "Initializing..." : "Load Practice Lab"}
          </button>
        }
      />

      <div className="flex-1 overflow-y-auto sn-scrollbar p-2.5 space-y-2.5">
        {/* Top HDvM-SN System Information Property Table matching ref_01.jpg */}
        <SummaryPanel>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-2">
            <table className="sn-summary-table">
              <tbody>
                <tr>
                  <th className="w-44">Storage System Name</th>
                  <td className="font-semibold">{ov.model}</td>
                </tr>
                <tr>
                  <th>Serial Number</th>
                  <td className="font-mono">{ov.serial}</td>
                </tr>
                <tr>
                  <th>System Health</th>
                  <td>
                    <StatusOrb status={ov.overall_status} />
                  </td>
                </tr>
                <tr>
                  <th>Simulation Clock</th>
                  <td className="font-mono">{formatSimTime(ov.clock_time)}</td>
                </tr>
              </tbody>
            </table>

            <table className="sn-summary-table">
              <tbody>
                <tr>
                  <th className="w-44">DKC Main Microcode</th>
                  <td className="font-mono">{info?.microcode ?? "—"}</td>
                </tr>
                <tr>
                  <th>SVP Baseline</th>
                  <td className="font-mono">{info?.svp ?? "—"}</td>
                </tr>
                <tr>
                  <th>Ports Online / Total</th>
                  <td className="font-mono">{metrics.onlinePorts} / {metrics.totalPorts}</td>
                </tr>
                <tr>
                  <th>Active Alerts / Faults</th>
                  <td className="font-mono">
                    {activeAlerts.length} alerts · {faults.data?.length ?? 0} faults
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </SummaryPanel>

        {/* Ops Center-style Status Alert Strip (inspired by ref_05.jpg, restrained enterprise palette) */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-2">
          {[
            {
              label: "Capacity Alerts",
              count: capAlerts,
              sub: `${storage.data?.pools.length ?? 0} pools · ${storage.data?.parity_groups.length ?? 0} PGs`,
              icon: HardDrive,
              tone: capAlerts > 0 ? "warning" : "normal",
              onClick: () => navigate("pools"),
            },
            {
              label: "Data Protection Alerts",
              count: replAlerts,
              sub: `${totalPairs} total copy pairs`,
              icon: Layers,
              tone: replAlerts > 0 || mon?.replication.status === "CRITICAL" ? "critical" : "normal",
              onClick: () => navigate("local-replication"),
            },
            {
              label: "Session Tasks (Failed)",
              count: failedTasks,
              sub: `${tasks.length} operations executed`,
              icon: Wrench,
              tone: failedTasks > 0 ? "warning" : "normal",
              onClick: () => navigate("tasks"),
            },
            {
              label: "Hardware Alerts",
              count: hwAlerts,
              sub: `${metrics.driveTotal} drives · ${hardware.data?.nodes.length ?? 0} nodes`,
              icon: Cpu,
              tone: hwAlerts > 0 ? "critical" : "normal",
              onClick: () => navigate("hardware"),
            },
          ].map((tile) => {
            const Icon = tile.icon;
            const borderTop =
              tile.tone === "critical"
                ? "border-t-[#b91c1c]"
                : tile.tone === "warning"
                  ? "border-t-[#b45309]"
                  : "border-t-[#4e8b28]";
            return (
              <button
                key={tile.label}
                type="button"
                onClick={tile.onClick}
                className={`text-left border border-[#c5c9cf] border-t-2 ${borderTop} bg-white px-3 py-2 hover:bg-[#f2f6fb] cursor-pointer transition-colors`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-[#2d3238] flex items-center gap-1.5">
                    <Icon className="size-3.5 text-[#5b626c]" />
                    {tile.label}
                  </span>
                  {tile.count === 0 ? (
                    <CheckCircle2 className="size-4 text-[#3d7a46]" />
                  ) : (
                    <span className="inline-flex min-w-5 h-5 items-center justify-center rounded-full bg-[#b91c1c] text-white font-mono text-[10px] font-bold px-1">
                      {tile.count}
                    </span>
                  )}
                </div>
                <p className="mt-1 font-mono text-[10px] text-[#5b626c]">{tile.sub}</p>
              </button>
            );
          })}
        </div>

        {/* HDvM-SN Allocation Summary Panel matching ref_01.jpg */}
        <section className="border border-[#b9bec5] bg-white">
          <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white">
            <span className="text-[11px] font-semibold">Allocation Summary</span>
            <span className="font-mono text-[10px] text-[#cfd5dd]">Derived from CanonicalStateTree</span>
          </div>
          <div className="grid grid-cols-1 xl:grid-cols-[260px_1fr]">
            {/* Visual Horizontal Bar */}
            <div className="p-3 border-b xl:border-b-0 xl:border-r border-[#d5d8dd] bg-[#f7f8fa] flex flex-col justify-center gap-2">
              <div className="text-[11px] font-semibold text-[#2c3137]">DP Pool Capacity Utilization</div>
              <div className="h-5 w-full border border-[#aeb4bc] bg-[#e5e8eb] overflow-hidden flex">
                <div
                  className={`h-full ${metrics.poolPct >= 90 ? "bg-[#b91c1c]" : metrics.poolPct >= 75 ? "bg-[#c7771a]" : "bg-[#5f9d3a]"}`}
                  style={{ width: `${Math.min(100, metrics.poolPct)}%` }}
                  title={`Used: ${metrics.poolPct.toFixed(2)}%`}
                />
              </div>
              <div className="flex justify-between font-mono text-[10px] text-[#4d545e]">
                <span>Used: {formatBytesCompact(metrics.usedPoolBytes)}</span>
                <span>{metrics.poolPct.toFixed(2)}%</span>
              </div>
              <div className="pt-1 border-t border-[#dcdfe4] flex justify-between font-mono text-[10px] text-[#5b626c]">
                <span>Total Pool Cap</span>
                <span className="text-[#1e2024] font-semibold">{formatBytesCompact(metrics.totalPoolBytes)}</span>
              </div>
            </div>

            {/* Lettered HDvM-SN Allocation Table */}
            <table className="sn-table">
              <thead>
                <tr>
                  <th className="w-64">Physical / Virtual Category</th>
                  <th className="text-right">Capacity</th>
                  <th className="text-right w-24">Ratio</th>
                  <th className="text-right w-32">Count</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>
                    <span className="inline-flex items-center gap-2">
                      <span className="inline-grid size-4 place-items-center bg-[#3b72b5] text-white font-mono text-[9px] font-bold">A</span>
                      Defined Logical Devices (LDEVs)
                    </span>
                  </td>
                  <td className="text-right font-mono">{formatBytes(metrics.definedLdevBytes)}</td>
                  <td className="text-right font-mono">
                    {metrics.totalPoolBytes > 0 ? `${((metrics.definedLdevBytes / metrics.totalPoolBytes) * 100).toFixed(2)}%` : "—"}
                  </td>
                  <td className="text-right font-mono">{storage.data?.ldevs.length ?? 0} LDEVs</td>
                </tr>
                <tr>
                  <td>
                    <span className="inline-flex items-center gap-2">
                      <span className="inline-grid size-4 place-items-center bg-[#5a9e41] text-white font-mono text-[9px] font-bold">B</span>
                      DP Pool (Used)
                    </span>
                  </td>
                  <td className="text-right font-mono">{formatBytes(metrics.usedPoolBytes)}</td>
                  <td className="text-right font-mono">{metrics.poolPct.toFixed(2)}%</td>
                  <td className="text-right font-mono">{storage.data?.pools.length ?? 0} Pools</td>
                </tr>
                <tr>
                  <td>
                    <span className="inline-flex items-center gap-2">
                      <span className="inline-grid size-4 place-items-center bg-[#84b86a] text-white font-mono text-[9px] font-bold">C</span>
                      DP Pool (Free)
                    </span>
                  </td>
                  <td className="text-right font-mono">{formatBytes(metrics.freePoolBytes)}</td>
                  <td className="text-right font-mono">
                    {metrics.totalPoolBytes > 0 ? `${((metrics.freePoolBytes / metrics.totalPoolBytes) * 100).toFixed(2)}%` : "0.00%"}
                  </td>
                  <td className="text-right font-mono">—</td>
                </tr>
                <tr>
                  <td>
                    <span className="inline-flex items-center gap-2">
                      <span className="inline-grid size-4 place-items-center bg-[#c89238] text-white font-mono text-[9px] font-bold">D</span>
                      Parity Group Raw Capacity
                    </span>
                  </td>
                  <td className="text-right font-mono">{formatBytes(metrics.totalPgRaw)}</td>
                  <td className="text-right font-mono">{metrics.pgPct.toFixed(2)}%</td>
                  <td className="text-right font-mono">{storage.data?.parity_groups.length ?? 0} PGs</td>
                </tr>
                <tr>
                  <td>
                    <span className="inline-flex items-center gap-2">
                      <span className="inline-grid size-4 place-items-center bg-[#7b8490] text-white font-mono text-[9px] font-bold">E</span>
                      Parity Group Available (Usable)
                    </span>
                  </td>
                  <td className="text-right font-mono">{formatBytes(metrics.availPgBytes)}</td>
                  <td className="text-right font-mono">
                    {metrics.totalPgRaw > 0 ? `${((metrics.availPgBytes / metrics.totalPgRaw) * 100).toFixed(2)}%` : "—"}
                  </td>
                  <td className="text-right font-mono">—</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        {/* Ops Center Clear Sight-inspired Capacity & Drive Summary Row (matching ref_08.jpg!) */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-2.5">
          {/* Pool Capacity Aggregate */}
          <div className="border border-[#c5c9cf] bg-white p-3 flex flex-col">
            <div className="text-[12px] font-semibold text-[#23272d] border-b border-[#e1e4e8] pb-1.5 mb-3">
              Pool Capacity Aggregate
            </div>
            <div className="flex items-center gap-4 flex-1">
              <div className="w-16 h-28 border border-[#b7bdc6] bg-[#e5e8eb] relative flex flex-col justify-end shrink-0">
                <div
                  className="w-full bg-[#6da33e] transition-all"
                  style={{ height: `${Math.min(100, Math.max(metrics.usedPoolBytes > 0 ? 3 : 0, metrics.poolPct))}%` }}
                />
                <div className="w-full border-t border-dashed border-[#b45309] absolute bottom-[80%] left-0" title="80% Warning Threshold" />
              </div>
              <div className="space-y-1.5 text-[11px]">
                <div className="font-mono text-[20px] font-semibold text-[#1e2024]">{metrics.poolPct.toFixed(2)}%</div>
                <div className="text-[#5b626c]">Total Pool Capacity</div>
                <div className="font-mono text-[14px] font-semibold">{formatBytesCompact(metrics.totalPoolBytes)}</div>
                <div className="font-mono text-[10px] text-[#5b626c]">
                  Used: {formatBytesCompact(metrics.usedPoolBytes)} · Free: {formatBytesCompact(metrics.freePoolBytes)}
                </div>
              </div>
            </div>
          </div>

          {/* Parity Group Capacity */}
          <div className="border border-[#c5c9cf] bg-white p-3 flex flex-col">
            <div className="text-[12px] font-semibold text-[#23272d] border-b border-[#e1e4e8] pb-1.5 mb-3">
              Parity Group Capacity
            </div>
            <div className="flex items-center gap-4 flex-1">
              <div className="w-16 h-28 border border-[#b7bdc6] bg-[#c9d2db] relative flex flex-col justify-end shrink-0">
                <div
                  className="w-full bg-[#4b5a69] transition-all"
                  style={{
                    height: `${metrics.totalPgRaw > 0 ? Math.min(100, (metrics.availPgBytes / metrics.totalPgRaw) * 100) : 0}%`,
                  }}
                />
              </div>
              <div className="space-y-1.5 text-[11px]">
                <div className="font-mono text-[20px] font-semibold text-[#1e2024]">
                  {metrics.totalPgRaw > 0 ? `${((metrics.availPgBytes / metrics.totalPgRaw) * 100).toFixed(1)}%` : "0.0%"}
                </div>
                <div className="text-[#5b626c]">Usable vs Raw Capacity</div>
                <div className="font-mono text-[14px] font-semibold">{formatBytesCompact(metrics.totalPgRaw)}</div>
                <div className="font-mono text-[10px] text-[#5b626c]">
                  Usable: {formatBytesCompact(metrics.availPgBytes)}
                </div>
              </div>
            </div>
          </div>

          {/* Internal Drive Summary Donut (matching ref_08.jpg!) */}
          <div className="border border-[#c5c9cf] bg-white p-3 flex flex-col">
            <div className="text-[12px] font-semibold text-[#23272d] border-b border-[#e1e4e8] pb-1.5 mb-3">
              Internal Drive Summary
            </div>
            <div className="flex items-center gap-4 flex-1">
              <svg width="116" height="116" viewBox="0 0 116 116" className="shrink-0">
                <circle cx="58" cy="58" r={donutRadius} fill="none" stroke="#e5e8eb" strokeWidth="14" />
                {familyEntries.map(([fam, stat]) => {
                  const frac = metrics.driveTotal > 0 ? stat.total / metrics.driveTotal : 0;
                  const dash = frac * donutCirc;
                  const el = (
                    <circle
                      key={fam}
                      cx="58"
                      cy="58"
                      r={donutRadius}
                      fill="none"
                      stroke={DRIVE_COLORS[fam] ?? "#64748b"}
                      strokeWidth="14"
                      strokeDasharray={`${dash} ${donutCirc - dash}`}
                      strokeDashoffset={-runningOffset}
                      transform="rotate(-90 58 58)"
                    />
                  );
                  runningOffset += dash;
                  return el;
                })}
                <text x="58" y="54" textAnchor="middle" className="fill-[#5b626c]" fontSize="9">
                  Total drives
                </text>
                <text x="58" y="69" textAnchor="middle" className="fill-[#1e2024]" fontSize="16" fontWeight="700" fontFamily="Consolas, monospace">
                  {metrics.driveTotal}
                </text>
              </svg>
              <div className="space-y-1.5 flex-1 min-w-0 text-[11px]">
                <div className="font-mono text-[10px] text-[#5b626c]">
                  Raw: <span className="text-[#1e2024] font-semibold">{formatBytesCompact(metrics.totalRawDriveBytes)}</span>
                </div>
                {familyEntries.length === 0 ? (
                  <div className="text-[#8d949e] text-[11px]">No drive inventory reported</div>
                ) : (
                  familyEntries.map(([fam, stat]) => (
                    <div key={fam} className="flex items-center justify-between gap-2 font-mono text-[10px]">
                      <span className="inline-flex items-center gap-1.5 truncate">
                        <span
                          className="size-2.5 shrink-0 inline-block"
                          style={{ backgroundColor: DRIVE_COLORS[fam] ?? "#64748b" }}
                        />
                        {fam}
                      </span>
                      <span className="shrink-0">
                        {stat.healthy}/{stat.total} OK
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Subsystem Health & Top Pools Split Grid */}
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-2.5">
          {/* Subsystem Health Summary */}
          <section className="border border-[#b9bec5] bg-white">
            <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white">
              <span className="text-[11px] font-semibold flex items-center gap-1.5">
                <Activity className="size-3" /> Subsystem Health Matrix
              </span>
              <button type="button" onClick={() => navigate("monitoring")} className="text-[10px] text-[#bcd4f5] underline cursor-pointer">
                Details
              </button>
            </div>
            <table className="sn-table">
              <thead>
                <tr>
                  <th>Subsystem</th>
                  <th>Status</th>
                  <th className="text-right">Total</th>
                  <th className="text-right">Healthy</th>
                  <th className="text-right">Degraded</th>
                  <th className="text-right">Failed</th>
                </tr>
              </thead>
              <tbody>
                {mon ? (
                  [mon.hardware, mon.storage, mon.connectivity, mon.replication].map((sub) => (
                    <tr
                      key={sub.subsystem}
                      className="cursor-pointer"
                      onClick={() =>
                        navigate(
                          sub.subsystem === "HARDWARE"
                            ? "hardware"
                            : sub.subsystem === "STORAGE"
                              ? "ldevs"
                              : sub.subsystem === "CONNECTIVITY"
                                ? "san"
                                : "local-replication"
                        )
                      }
                    >
                      <td className="font-semibold">{sub.subsystem}</td>
                      <td><StatusOrb status={sub.status} /></td>
                      <td className="text-right font-mono">{sub.total_resources}</td>
                      <td className="text-right font-mono text-[#2d6e35]">{sub.healthy_resources}</td>
                      <td className="text-right font-mono text-[#a14a08]">{sub.degraded_resources}</td>
                      <td className="text-right font-mono text-[#a81c1c]">{sub.failed_resources}</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="text-center text-[#8d949e] py-4">No Data</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>

          {/* Top Pools (matching ref_04.jpg Top Pools With Used Capacity!) */}
          <section className="border border-[#b9bec5] bg-white">
            <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white">
              <span className="text-[11px] font-semibold flex items-center gap-1.5">
                <Server className="size-3" /> Top Pools With Used Capacity
              </span>
              <button type="button" onClick={() => navigate("pools")} className="text-[10px] text-[#bcd4f5] underline cursor-pointer">
                View All Pools
              </button>
            </div>
            <table className="sn-table">
              <thead>
                <tr>
                  <th>Pool ID / Name</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th className="text-right">Total</th>
                  <th className="text-right">Used</th>
                  <th className="text-right">Usage</th>
                </tr>
              </thead>
              <tbody>
                {(storage.data?.pools ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center text-[#8d949e] py-4">No Data</td>
                  </tr>
                ) : (
                  [...(storage.data?.pools ?? [])]
                    .sort((a, b) => b.used_capacity_bytes - a.used_capacity_bytes)
                    .slice(0, 6)
                    .map((p) => (
                      <tr key={p.pool_id} className="cursor-pointer" onClick={() => navigate("pools", { poolId: p.pool_id })}>
                        <td>
                          <button type="button" className="sn-link font-mono">
                            {p.pool_name} ({p.pool_id})
                          </button>
                        </td>
                        <td className="font-mono">{p.pool_type}</td>
                        <td><StatusPill status={p.status} /></td>
                        <td className="text-right font-mono">{formatBytesCompact(p.total_capacity_bytes)}</td>
                        <td className="text-right font-mono">{formatBytesCompact(p.used_capacity_bytes)}</td>
                        <td className="text-right font-mono">{Number(p.usage_rate ?? 0).toFixed(1)}%</td>
                      </tr>
                    ))
                )}
              </tbody>
            </table>
          </section>
        </div>

        {/* Active Issues Banner if any */}
        {mon && [mon.hardware, mon.storage, mon.connectivity, mon.replication].some((s) => s.issues.length > 0) && (
          <section className="border border-[#c98484] bg-[#fdf2f2]">
            <div className="flex items-center gap-1.5 px-3 py-1.5 bg-[#f7dfdf] border-b border-[#e2b4b4] text-[#7c1d1d] font-semibold text-[11px]">
              <ShieldAlert className="size-3.5" />
              Active Subsystem Issues Reported by MonitoringEngine
            </div>
            <ul className="divide-y divide-[#ebd0d0] text-[11px] font-mono text-[#5e1818]">
              {[mon.hardware, mon.storage, mon.connectivity, mon.replication]
                .flatMap((s) => s.issues.map((iss) => ({ sub: s.subsystem, iss })))
                .map((item, idx) => (
                  <li key={idx} className="px-3 py-1.5 flex items-center gap-2">
                    <AlertTriangle className="size-3 text-[#b91c1c] shrink-0" />
                    <span className="font-semibold">[{item.sub}]</span>
                    <span>{item.iss}</span>
                  </li>
                ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
