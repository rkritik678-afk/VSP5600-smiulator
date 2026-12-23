import { useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowRightLeft,
  CheckCircle2,
  Info,
  Play,
  PlusSquare,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { useOverviewQuery, useVolumeMigrationsQuery } from "@/api/queries";
import { traineeApi } from "@/api/client";
import type {
  MigrationDestinationVolume,
  MigrationSourceVolume,
  VolumeMigrationTask,
} from "@/api/types";
import { formatBytes, formatBytesCompact, formatLdevSn, formatSimTime, nowTimeLabel } from "@/lib/format";
import { SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";
import { ErrorPanel } from "@/components/sn/ErrorPanel";
import { WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

interface ValidationPreview {
  valid: boolean;
  source_ldev_id: number;
  source_ldev_hex: string;
  source_external_system: string;
  dest_ldev_id: number;
  dest_ldev_hex: string;
  dest_pool_name: string;
  capacity_bytes: number;
  dest_capacity_bytes: number;
  message: string;
}

export function VolumeMigrationPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, navigate, requestQuickAction } = useConsole();
  const overview = useOverviewQuery();
  const migQuery = useVolumeMigrationsQuery();

  const [primaryId, setPrimaryId] = useState<string>("");
  const [secondaryId, setSecondaryId] = useState<string>("");
  const [validationErr, setValidationErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [preview, setPreview] = useState<ValidationPreview | null>(null);
  const [activeTask, setActiveTask] = useState<VolumeMigrationTask | null>(null);
  const [selectedHistory, setSelectedHistory] = useState<VolumeMigrationTask | null>(null);
  const [busy, setBusy] = useState(false);

  const d = migQuery.data;

  const selectedSource: MigrationSourceVolume | null = useMemo(() => {
    if (!d || !primaryId) return null;
    return d.source_volumes.find((s) => String(s.ldev_id) === primaryId) ?? null;
  }, [d, primaryId]);

  const selectedDest: MigrationDestinationVolume | null = useMemo(() => {
    if (!d || !secondaryId) return null;
    return d.destination_volumes.find((v) => String(v.ldev_id) === secondaryId) ?? null;
  }, [d, secondaryId]);

  if (migQuery.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Volume Migration" breadcrumbs={["VSP 5600", "Volume Migration"]} />
        <StateMessage kind="loading" message="Loading external and internal volumes..." />
      </div>
    );
  }

  if (migQuery.isError || !d) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader
          title="Volume Migration"
          breadcrumbs={["VSP 5600", "Volume Migration"]}
          onRefresh={() => void migQuery.refetch()}
        />
        <StateMessage kind="error" onRetry={() => void migQuery.refetch()} />
      </div>
    );
  }

  const handleValidateAndConfirm = async () => {
    setValidationErr(null);
    setPreview(null);
    if (!primaryId) {
      setValidationErr({ status: 400, message: "Select an eligible external volume as Primary Volume." });
      return;
    }
    if (!secondaryId) {
      setValidationErr({
        status: 400,
        message: "Select an empty, unmapped internal volume as Secondary Volume (or create one in Logical Devices first).",
      });
      return;
    }

    setBusy(true);
    try {
      const res = await traineeApi.post<
        { success: boolean; valid: boolean; error?: string } & Partial<ValidationPreview>
      >("/api/v1/trainee/uvm/migrations/validate", {
        source_ldev_id: Number(primaryId),
        dest_ldev_id: Number(secondaryId),
      });
      if (!res.success || !res.valid) {
        setValidationErr({ status: 400, message: res.error || "Migration validation failed." });
        return;
      }
      setPreview(res as ValidationPreview);
      setConfirmOpen(true);
    } catch (e) {
      setValidationErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  const handleStartMigration = async () => {
    if (!preview) return;
    setBusy(true);
    setValidationErr(null);
    try {
      const res = await traineeApi.post<{
        success: boolean;
        migration?: VolumeMigrationTask;
        error?: string;
      }>("/api/v1/trainee/uvm/migrations/start", {
        source_ldev_id: preview.source_ldev_id,
        dest_ldev_id: preview.dest_ldev_id,
      });
      if (!res.success || !res.migration) {
        setValidationErr({ status: 400, message: res.error || "Failed to start volume migration." });
        setConfirmOpen(false);
        return;
      }
      setConfirmOpen(false);
      setActiveTask(res.migration);
      setSelectedHistory(res.migration);
      recordTask({
        interface: "TRAINEE",
        operation: "Start Volume Migration",
        target: `${res.migration.task_id} (${res.migration.source_ldev_hex} → ${res.migration.dest_ldev_hex})`,
        status: "Running",
        message: res.migration.result_summary,
      });
      pushToast(
        "info",
        "Volume Migration Started",
        `Task ${res.migration.task_id} is In Progress. Click Finish Migration to complete.`
      );
      await qc.invalidateQueries();
    } catch (e) {
      setValidationErr(toBackendErrorInfo(e));
      setConfirmOpen(false);
    } finally {
      setBusy(false);
    }
  };

  const handleCompleteMigration = async (taskId: string) => {
    setBusy(true);
    setValidationErr(null);
    try {
      const res = await traineeApi.post<{
        success: boolean;
        migration?: VolumeMigrationTask;
        error?: string;
      }>(`/api/v1/trainee/uvm/migrations/${encodeURIComponent(taskId)}/complete`, {});
      if (res.migration) {
        setActiveTask(res.migration.status === "In Progress" ? res.migration : null);
        setSelectedHistory(res.migration);
      }
      if (!res.success) {
        recordTask({
          interface: "TRAINEE",
          operation: "Complete Volume Migration",
          target: taskId,
          status: "Failed",
          message: res.error || "Migration failed during final verification.",
        });
        pushToast("error", "Migration Failed", res.error || "Verification failed.");
      } else {
        recordTask({
          interface: "TRAINEE",
          operation: "Complete Volume Migration",
          target: taskId,
          status: "Completed",
          message: res.migration?.result_summary || "Migration completed.",
        });
        pushToast("success", "Migration Completed", `Task ${taskId} completed cleanly.`);
        setPrimaryId("");
        setSecondaryId("");
      }
      await qc.invalidateQueries();
    } catch (e) {
      setValidationErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  const handleAbortMigration = async (taskId: string) => {
    setBusy(true);
    try {
      const res = await traineeApi.post<{
        success: boolean;
        migration?: VolumeMigrationTask;
        error?: string;
      }>(`/api/v1/trainee/uvm/migrations/${encodeURIComponent(taskId)}/fail`, {
        reason: "Migration aborted by operator before completion.",
      });
      if (!res.success) {
        pushToast("error", "Abort Failed", res.error || "Could not abort migration.");
      } else {
        setActiveTask(null);
        if (res.migration) setSelectedHistory(res.migration);
        recordTask({
          interface: "TRAINEE",
          operation: "Abort Volume Migration",
          target: taskId,
          status: "Failed",
          message: "Migration aborted by operator.",
        });
        pushToast("warning", "Migration Aborted", `Task ${taskId} marked as Failed.`);
      }
      await qc.invalidateQueries();
    } catch (e) {
      pushToast("error", "Abort Failed", toBackendErrorInfo(e).message);
    } finally {
      setBusy(false);
    }
  };

  const historyCols: GridColumn<VolumeMigrationTask>[] = [
    {
      key: "task_id",
      header: "Task ID",
      width: "96px",
      sortable: true,
      render: (r) => <span className="font-mono font-semibold text-[#1453a6]">{r.task_id}</span>,
    },
    {
      key: "source_ldev_id",
      header: "Source External LDEV",
      width: "126px",
      render: (r) => <span className="font-mono">{formatLdevSn(r.source_ldev_id)}</span>,
    },
    {
      key: "source_external_system_name",
      header: "Source External Storage",
      render: (r) => <span className="text-[10.5px]">{r.source_external_system_name}</span>,
    },
    {
      key: "dest_ldev_id",
      header: "Dest Internal LDEV",
      width: "122px",
      render: (r) => <span className="font-mono font-semibold">{formatLdevSn(r.dest_ldev_id)}</span>,
    },
    {
      key: "dest_pool_name",
      header: "Dest Storage Pool",
      width: "145px",
      render: (r) => <span className="font-mono text-[10.5px]">{r.dest_pool_name}</span>,
    },
    {
      key: "capacity_bytes",
      header: "Capacity",
      width: "88px",
      align: "right",
      render: (r) => <span className="font-mono">{formatBytesCompact(r.capacity_bytes)}</span>,
    },
    {
      key: "status",
      header: "Status",
      width: "110px",
      sortable: true,
      render: (r) => <StatusOrb status={r.status} />,
    },
    {
      key: "start_time",
      header: "Start Time",
      width: "140px",
      render: (r) => <span className="font-mono text-[10px]">{formatSimTime(r.start_time)}</span>,
    },
    {
      key: "completion_time",
      header: "Completion Time",
      width: "140px",
      render: (r) => (
        <span className="font-mono text-[10px]">
          {r.completion_time !== null ? formatSimTime(r.completion_time) : "—"}
        </span>
      ),
    },
    {
      key: "result_summary",
      header: "Result Summary",
      render: (r) => <span className="text-[10.5px] truncate block max-w-[260px]" title={r.result_summary}>{r.result_summary}</span>,
    },
  ];

  const liveActiveTask =
    activeTask
      ? d.migrations.find((m) => m.task_id === activeTask.task_id && (m.status === "Pending" || m.status === "In Progress")) ?? null
      : d.migrations.find((m) => m.status === "Pending" || m.status === "In Progress") ?? null;

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Volume Migration"
        breadcrumbs={[
          `${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`,
          "External Storages",
          "Volume Migration",
        ]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void migQuery.refetch()}
        refreshing={migQuery.isFetching}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-40">Eligible Sources</th>
              <td className="font-mono w-20">
                {d.summary.eligible_sources} / {d.summary.total_sources}
              </td>
              <th className="w-44">Eligible Destinations</th>
              <td className="font-mono w-20">
                {d.summary.eligible_destinations} / {d.summary.total_destinations}
              </td>
              <th className="w-28">In Progress</th>
              <td className={`font-mono w-16 ${d.summary.active_count > 0 ? "text-[#a14a08] font-semibold" : ""}`}>
                {d.summary.active_count}
              </td>
              <th className="w-28">Completed</th>
              <td className="font-mono w-16 text-[#2d6e35] font-semibold">{d.summary.completed_count}</td>
              <th className="w-24">Failed</th>
              <td className={`font-mono ${d.summary.failed_count > 0 ? "text-[#a81c1c] font-semibold" : ""}`}>
                {d.summary.failed_count}
              </td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <div className="mx-2 mt-1.5 flex items-start justify-between gap-2 border border-[#c9b37e] bg-[#fdf9ef] px-2.5 py-1.5 text-[10.5px] text-[#594318]">
        <div className="flex items-start gap-2">
          <Info className="size-3.5 shrink-0 mt-0.5" />
          <span>{d.simulation_notice}</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            className="sn-btn-light h-[20px] text-[10px]"
            onClick={() => navigate("external-storage")}
          >
            External Storage
          </button>
          <button
            type="button"
            className="sn-btn-light h-[20px] text-[10px]"
            onClick={() => {
              navigate("ldevs");
              requestQuickAction("create-ldev");
            }}
          >
            <PlusSquare className="size-3" /> Create Internal Volume
          </button>
        </div>
      </div>

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2 overflow-y-auto sn-scrollbar">
        {/* Configuration & Volume Selection Panel */}
        <div className="border border-[#b9bec5] bg-white shrink-0">
          <div className="flex items-center justify-between bg-[#e9ecef] border-b border-[#c5c9cf] px-3 py-1.5">
            <div className="flex items-center gap-2 text-[11.5px] font-semibold text-[#1e2024]">
              <ArrowRightLeft className="size-3.5 text-[#1f5fb8]" />
              <span>Migration Configuration &amp; Volume Selection</span>
            </div>
            <span className="font-mono text-[10px] text-[#5b626c]">
              External Volume → Empty Unmapped Internal Volume
            </span>
          </div>

          <div className="p-3 space-y-2.5">
            {validationErr && (
              <ErrorPanel error={validationErr} onDismiss={() => setValidationErr(null)} />
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
              {/* Primary Volume (Source External) */}
              <div className="border border-[#cfd4da] bg-[#f8f9fa] p-2.5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-[#1e2024]">
                    Primary Volume (Source External Volume)
                  </span>
                  <StatusPill status="External Source" tone="warning" />
                </div>
                <select
                  aria-label="Primary Volume"
                  className="sn-select w-full font-mono text-[11px]"
                  value={primaryId}
                  onChange={(e) => {
                    setPrimaryId(e.target.value);
                    setValidationErr(null);
                  }}
                >
                  <option value="">-- Select mapped external volume --</option>
                  {d.source_volumes.map((s) => (
                    <option key={s.ldev_id} value={String(s.ldev_id)}>
                      {formatLdevSn(s.ldev_id)} ({s.ldev_name}) — {formatBytesCompact(s.capacity_bytes)} — {s.external_system_name} [{s.status}{s.eligible ? "" : " - Ineligible"}]
                    </option>
                  ))}
                </select>
                {d.source_volumes.length === 0 ? (
                  <div className="text-[10.5px] text-[#8d949e]">
                    No mapped external volumes found. Map an external volume in{" "}
                    <button type="button" className="sn-link" onClick={() => navigate("external-storage")}>
                      External Storages
                    </button>{" "}
                    first.
                  </div>
                ) : selectedSource ? (
                  <table className="sn-summary-table text-[10.5px]">
                    <tbody>
                      <tr>
                        <th className="w-32">LDEV / Ext Vol</th>
                        <td className="font-mono">
                          {formatLdevSn(selectedSource.ldev_id)} / {selectedSource.ext_vol_id}
                        </td>
                        <th className="w-24">Capacity</th>
                        <td className="font-mono">{formatBytes(selectedSource.capacity_bytes)}</td>
                      </tr>
                      <tr>
                        <th>External Array</th>
                        <td>{selectedSource.external_system_name}</td>
                        <th>Status</th>
                        <td><StatusOrb status={selectedSource.status} /></td>
                      </tr>
                      {!selectedSource.eligible && selectedSource.ineligible_reason && (
                        <tr>
                          <th>Eligibility</th>
                          <td colSpan={3} className="text-[#a81c1c] font-medium">
                            {selectedSource.ineligible_reason}
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                ) : (
                  <div className="text-[10.5px] text-[#5b626c]">
                    Select a mapped external volume. Unavailable or disconnected external storage cannot be migrated.
                  </div>
                )}
              </div>

              {/* Secondary Volume (Destination Internal) */}
              <div className="border border-[#cfd4da] bg-[#f8f9fa] p-2.5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-[#1e2024]">
                    Secondary Volume (Destination Internal Volume)
                  </span>
                  <StatusPill status="Internal Unmapped" tone="info" />
                </div>
                <select
                  aria-label="Secondary Volume"
                  className="sn-select w-full font-mono text-[11px]"
                  value={secondaryId}
                  onChange={(e) => {
                    setSecondaryId(e.target.value);
                    setValidationErr(null);
                  }}
                >
                  <option value="">-- Select empty internal volume --</option>
                  {d.destination_volumes.map((v) => (
                    <option key={v.ldev_id} value={String(v.ldev_id)}>
                      {formatLdevSn(v.ldev_id)} ({v.ldev_name}) — {formatBytesCompact(v.capacity_bytes)} — {v.pool_name} [{v.eligible ? "Eligible" : `Blocked: ${v.ineligible_reason}`}]
                    </option>
                  ))}
                </select>
                {selectedDest ? (
                  <table className="sn-summary-table text-[10.5px]">
                    <tbody>
                      <tr>
                        <th className="w-32">LDEV ID / Name</th>
                        <td className="font-mono">
                          {formatLdevSn(selectedDest.ldev_id)} ({selectedDest.ldev_name})
                        </td>
                        <th className="w-24">Capacity</th>
                        <td className="font-mono">{formatBytes(selectedDest.capacity_bytes)}</td>
                      </tr>
                      <tr>
                        <th>Pool / PG</th>
                        <td className="font-mono">{selectedDest.pool_name}</td>
                        <th>Host Paths</th>
                        <td className={`font-mono ${selectedDest.host_lu_path_count > 0 ? "text-[#a81c1c] font-semibold" : "text-[#2d6e35]"}`}>
                          {selectedDest.host_lu_path_count}
                        </td>
                      </tr>
                      {!selectedDest.eligible && selectedDest.ineligible_reason && (
                        <tr>
                          <th>Eligibility</th>
                          <td colSpan={3} className="text-[#a81c1c] font-medium">
                            {selectedDest.ineligible_reason}
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                ) : (
                  <div className="text-[10.5px] text-[#5b626c]">
                    Destination must be an empty, unmapped internal volume with capacity ≥ source volume. Create one in{" "}
                    <button
                      type="button"
                      className="sn-link"
                      onClick={() => {
                        navigate("ldevs");
                        requestQuickAction("create-ldev");
                      }}
                    >
                      Logical Devices
                    </button>{" "}
                    before migrating.
                  </div>
                )}
              </div>
            </div>

            {/* Execution Controls */}
            <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-[#e1e4e8]">
              <div className="text-[10.5px] text-[#5b626c]">
                Destination volume remains unmapped during migration. Duplicate or conflicting migrations are blocked.
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  className="sn-btn"
                  disabled={busy}
                  onClick={() => {
                    setPrimaryId("");
                    setSecondaryId("");
                    setValidationErr(null);
                  }}
                >
                  Clear Selection
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-primary"
                  disabled={busy || !primaryId || !secondaryId}
                  onClick={() => void handleValidateAndConfirm()}
                >
                  <Play className="size-3" /> Validate &amp; Migrate
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Active Execution State Panel */}
        {liveActiveTask && (
          <div className="border border-[#1f5fb8] bg-[#eef4fc] p-3 shrink-0 space-y-2 text-[11px]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 font-semibold text-[#143c75]">
                <RefreshCw className="size-4 animate-spin text-[#1f5fb8]" />
                <span>
                  Active Migration Task: <span className="font-mono">{liveActiveTask.task_id}</span> (
                  {formatLdevSn(liveActiveTask.source_ldev_id)} → {formatLdevSn(liveActiveTask.dest_ldev_id)})
                </span>
                <StatusPill status={liveActiveTask.status} tone="warning" />
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  className="sn-btn sn-btn-primary"
                  disabled={busy}
                  onClick={() => void handleCompleteMigration(liveActiveTask.task_id)}
                >
                  <CheckCircle2 className="size-3" /> Finish Migration
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-danger"
                  disabled={busy}
                  onClick={() => void handleAbortMigration(liveActiveTask.task_id)}
                >
                  <XCircle className="size-3" /> Abort / Mark Failed
                </button>
              </div>
            </div>
            <div className="h-2 w-full bg-[#d3e0f2] border border-[#9dbbe3] overflow-hidden">
              <div
                className="h-full bg-[#1f5fb8] transition-all"
                style={{ width: `${liveActiveTask.progress_pct}%` }}
              />
            </div>
            <div className="text-[10.5px] text-[#28456e]">{liveActiveTask.result_summary}</div>
          </div>
        )}

        {/* Migration History Table */}
        <div className="flex-1 min-h-[220px] flex flex-col">
          <DataGrid
            data={d.migrations}
            columns={historyCols}
            getRowId={(r) => r.task_id}
            onRowClick={(r) => setSelectedHistory(r)}
            activeRowId={selectedHistory?.task_id ?? null}
            filterText={(r) =>
              `${r.task_id} ${r.source_ldev_hex} ${r.dest_ldev_hex} ${r.source_external_system_name} ${r.status} ${r.result_summary}`
            }
            emptyText="No volume migration tasks recorded yet. Select a Primary external volume and Secondary internal volume above to begin."
            toolbar={
              <div className="text-[11px] font-semibold text-[#1e2024]">
                Migration History &amp; Task Details ({d.migrations.length})
              </div>
            }
          />
        </div>

        {/* Selected Task Result Details */}
        {selectedHistory && (
          <div className="shrink-0 border border-[#b9bec5] bg-white p-2.5 text-[11px] space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="font-semibold">
                Task Details — <span className="font-mono text-[#1453a6]">{selectedHistory.task_id}</span>
              </span>
              <StatusOrb status={selectedHistory.status} />
            </div>
            <table className="sn-summary-table text-[10.5px]">
              <tbody>
                <tr>
                  <th className="w-40">Source External LDEV</th>
                  <td className="font-mono">{formatLdevSn(selectedHistory.source_ldev_id)} ({selectedHistory.source_ext_vol_id})</td>
                  <th className="w-40">Source External Storage</th>
                  <td>{selectedHistory.source_external_system_name}</td>
                </tr>
                <tr>
                  <th>Dest Internal LDEV</th>
                  <td className="font-mono">{formatLdevSn(selectedHistory.dest_ldev_id)}</td>
                  <th>Dest Storage Pool</th>
                  <td className="font-mono">{selectedHistory.dest_pool_name}</td>
                </tr>
                <tr>
                  <th>Volume Capacity</th>
                  <td className="font-mono">{formatBytes(selectedHistory.capacity_bytes)}</td>
                  <th>Start / Completion</th>
                  <td className="font-mono text-[10px]">
                    {formatSimTime(selectedHistory.start_time)} /{" "}
                    {selectedHistory.completion_time !== null ? formatSimTime(selectedHistory.completion_time) : "In Progress"}
                  </td>
                </tr>
                <tr>
                  <th>Result Summary</th>
                  <td colSpan={3} className={selectedHistory.status === "Failed" ? "text-[#a81c1c]" : ""}>
                    {selectedHistory.result_summary}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Migration Confirmation Dialog */}
      <WizardDialog
        open={confirmOpen && Boolean(preview)}
        title="Confirm Volume Migration"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setConfirmOpen(false)}
        submitting={busy}
        widthClass="max-w-[560px]"
        finishLabel="Migrate"
        onFinish={() => void handleStartMigration()}
        steps={[
          {
            label: "Confirm Migration",
            content: preview ? (
              <div className="space-y-2.5 text-[11px]">
                <div className="flex items-start gap-2 border border-[#c9b37e] bg-[#fdf9ef] p-2 text-[#594318]">
                  <ShieldAlert className="size-4 shrink-0 mt-0.5" />
                  <span>
                    Simulated external-to-internal volume migration. Verify the source external volume and empty unmapped destination internal volume before starting.
                  </span>
                </div>
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th className="w-44">Primary (Source External)</th>
                      <td className="font-mono font-semibold">{formatLdevSn(preview.source_ldev_id)} ({preview.source_external_system})</td>
                    </tr>
                    <tr>
                      <th>Secondary (Dest Internal)</th>
                      <td className="font-mono font-semibold">{formatLdevSn(preview.dest_ldev_id)} ({preview.dest_pool_name})</td>
                    </tr>
                    <tr>
                      <th>Source / Dest Capacity</th>
                      <td className="font-mono">{formatBytes(preview.capacity_bytes)} → {formatBytes(preview.dest_capacity_bytes)}</td>
                    </tr>
                    <tr>
                      <th>Destination Mapping</th>
                      <td>Remains <strong>Unmapped</strong> during migration</td>
                    </tr>
                    <tr>
                      <th>Validation Status</th>
                      <td className="text-[#2d6e35] font-semibold">{preview.message}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            ) : null,
          },
        ]}
      />
    </div>
  );
}
