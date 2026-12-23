import { useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, Settings2, Info } from "lucide-react";
import { useOverviewQuery, useStorageQuery } from "@/api/queries";
import { traineeApi } from "@/api/client";
import type { StoragePool } from "@/api/types";
import { formatBytes, formatBytesCompact, formatLdevSn, nowTimeLabel } from "@/lib/format";
import { SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb } from "@/components/sn/StatusDot";
import { ConfirmDialog, WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

export function PoolsPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, selectedPoolFilter, setSelectedPoolFilter, triggerAction, clearQuickAction, navigate } = useConsole();
  const overview = useOverviewQuery();
  const storage = useStorageQuery();

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [inspectPool, setInspectPool] = useState<StoragePool | null>(null);

  // Create Pool wizard (linked to Parity Groups — no manual capacity typing!)
  const [createOpen, setCreateOpen] = useState(false);
  const [createStep, setCreateStep] = useState(0);
  const [poolIdInput, setPoolIdInput] = useState("1");
  const [poolNameInput, setPoolNameInput] = useState("DP_POOL_01");
  const [poolTypeInput, setPoolTypeInput] = useState<"DP" | "HTI">("DP");
  const [selectedPgIds, setSelectedPgIds] = useState<string[]>([]);
  const [warnPct, setWarnPct] = useState("80");
  const [deplPct, setDeplPct] = useState("100");

  // Edit / Expand Pool dialog
  const [editTarget, setEditTarget] = useState<StoragePool | null>(null);
  const [editName, setEditName] = useState("");
  const [editWarn, setEditWarn] = useState("80");
  const [editDepl, setEditDepl] = useState("100");
  const [expandPgIds, setExpandPgIds] = useState<string[]>([]);

  // Delete confirm
  const [deleteTarget, setDeleteTarget] = useState<StoragePool | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [dialogErr, setDialogErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  const allocatedPgSet = useMemo(() => {
    const s = new Set<string>();
    for (const p of storage.data?.pools ?? []) {
      for (const pgid of p.backing_parity_group_ids ?? []) s.add(pgid);
    }
    return s;
  }, [storage.data]);

  const eligiblePgs = useMemo(
    () => (storage.data?.parity_groups ?? []).filter((pg) => !allocatedPgSet.has(pg.parity_group_id) && pg.available_capacity_bytes > 0),
    [storage.data, allocatedPgSet]
  );

  const autoCalc = useMemo(() => {
    let raw = 0;
    let usable = 0;
    for (const pgid of selectedPgIds) {
      const pg = storage.data?.parity_groups.find((p) => p.parity_group_id === pgid);
      if (pg) {
        raw += pg.total_capacity_bytes;
        usable += pg.available_capacity_bytes;
      }
    }
    return { raw, usable };
  }, [selectedPgIds, storage.data]);

  const openCreate = () => {
    const maxId = (storage.data?.pools ?? []).reduce((m, p) => Math.max(m, p.pool_id), -1);
    const next = maxId + 1;
    setPoolIdInput(String(next));
    setPoolNameInput(`DP_POOL_${String(next).padStart(2, "0")}`);
    setPoolTypeInput("DP");
    setSelectedPgIds(eligiblePgs.length > 0 ? [eligiblePgs[0].parity_group_id] : []);
    setWarnPct("80");
    setDeplPct("100");
    setCreateStep(0);
    setDialogErr(null);
    setCreateOpen(true);
  };

  useEffect(() => {
    if (triggerAction === "create-pool") {
      clearQuickAction();
      openCreate();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [triggerAction]);

  useEffect(() => {
    if (selectedPoolFilter !== null && storage.data) {
      const found = storage.data.pools.find((p) => p.pool_id === selectedPoolFilter);
      if (found) setInspectPool(found);
    }
  }, [selectedPoolFilter, storage.data]);

  if (storage.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Pools" breadcrumbs={["VSP 5600", "Pools"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (storage.isError || !storage.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Pools" breadcrumbs={["VSP 5600", "Pools"]} onRefresh={() => void storage.refetch()} />
        <StateMessage kind="error" onRetry={() => void storage.refetch()} />
      </div>
    );
  }

  const pools = storage.data.pools;
  const totalCap = pools.reduce((a, p) => a + p.total_capacity_bytes, 0);
  const usedCap = pools.reduce((a, p) => a + p.used_capacity_bytes, 0);
  const activePool = inspectPool ?? pools[0] ?? null;
  const linkedLdevs = activePool ? storage.data.ldevs.filter((l) => l.pool_id === activePool.pool_id && !l.is_pool_vol) : [];
  const selectedRow = selectedIds.length === 1 ? pools.find((p) => String(p.pool_id) === selectedIds[0]) ?? null : null;

  const columns: GridColumn<StoragePool>[] = [
    { key: "pool_id", header: "Pool ID", width: "70px", sortable: true, render: (r) => <span className="font-mono font-semibold">{r.pool_id}</span> },
    {
      key: "pool_name",
      header: "Pool Name",
      sortable: true,
      render: (r) => (
        <button
          type="button"
          className="sn-link font-medium"
          onClick={(e) => { e.stopPropagation(); setInspectPool(r); setSelectedPoolFilter(r.pool_id); }}
        >
          {r.pool_name}
        </button>
      ),
    },
    { key: "pool_type", header: "Type", width: "72px", sortable: true, render: (r) => <span className="font-mono">{r.pool_type}</span> },
    { key: "status", header: "Status", width: "92px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    {
      key: "pgs",
      header: "Backing Parity Groups",
      render: (r) => (
        <span className="font-mono text-[10px]">
          {(r.backing_parity_group_ids ?? []).length > 0 ? (r.backing_parity_group_ids ?? []).join(", ") : "Baseline Pool"}
        </span>
      ),
    },
    { key: "total_capacity_bytes", header: "Usable Capacity", align: "right", sortable: true, render: (r) => <span className="font-mono">{formatBytes(r.total_capacity_bytes)}</span> },
    { key: "used_capacity_bytes", header: "Used Capacity", align: "right", sortable: true, render: (r) => <span className="font-mono">{formatBytes(r.used_capacity_bytes)}</span> },
    {
      key: "usage_rate",
      header: "Utilization",
      width: "145px",
      sortable: true,
      render: (r) => {
        const pct = Number(r.usage_rate ?? 0);
        const color = pct >= r.depletion_threshold ? "bg-[#b91c1c]" : pct >= r.warning_threshold ? "bg-[#d97706]" : "bg-[#5a9e41]";
        return (
          <div className="flex items-center gap-2">
            <div className="w-16 h-2.5 bg-[#e2e5e9] border border-[#b7bdc6] overflow-hidden">
              <div className={`h-full ${color}`} style={{ width: `${Math.min(100, pct)}%` }} />
            </div>
            <span className="font-mono text-[10px]">{pct.toFixed(1)}%</span>
          </div>
        );
      },
    },
    {
      key: "thresholds",
      header: "Warn / Depl",
      width: "90px",
      align: "center",
      render: (r) => <span className="font-mono text-[10px]">{r.warning_threshold}% / {r.depletion_threshold}%</span>,
    },
    {
      key: "ldevs",
      header: "DP-VOLs",
      width: "76px",
      align: "right",
      render: (r) => <span className="font-mono">{storage.data!.ldevs.filter((l) => l.pool_id === r.pool_id && !l.is_pool_vol).length}</span>,
    },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Pools"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Pools"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void storage.refetch()}
        refreshing={storage.isFetching}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-36">Number of Pools</th>
              <td className="font-mono w-20">{pools.length}</td>
              <th className="w-40">Total Pool Capacity</th>
              <td className="font-mono w-32">{formatBytesCompact(totalCap)}</td>
              <th className="w-36">Used Capacity</th>
              <td className="font-mono w-32">{formatBytesCompact(usedCap)}</td>
              <th className="w-36">Overall Usage</th>
              <td className="font-mono font-semibold">{totalCap > 0 ? `${((usedCap / totalCap) * 100).toFixed(2)}%` : "0.00%"}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <div className="mx-2 mt-1.5 flex items-start gap-2 border border-[#b6c8e0] bg-[#eef4fc] px-2.5 py-1.5 text-[10.5px] text-[#1a3e70]">
        <Info className="size-3.5 shrink-0 mt-0.5" />
        <span>
          <strong>HDP vs HDT Note:</strong> Pool capacity is automatically summed from selected Parity Groups. Dynamic Tiering (HDT) is not offered here because the baseline simulator contains a single drive family (NVMe SSD). HDT applies when combining multiple drive tiers (e.g., SSD + SAS + NL-SAS).
        </span>
      </div>

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2">
        <DataGrid
          data={pools}
          columns={columns}
          getRowId={(r) => String(r.pool_id)}
          selectable
          selectedIds={selectedIds}
          onSelectionChange={setSelectedIds}
          onRowClick={(r) => { setInspectPool(r); setSelectedPoolFilter(r.pool_id); }}
          activeRowId={activePool ? String(activePool.pool_id) : null}
          filterText={(r) => `${r.pool_id} ${r.pool_name} ${r.pool_type} ${r.status} ${(r.backing_parity_group_ids ?? []).join(" ")}`}
          toolbar={
            <>
              <button type="button" className="sn-btn sn-btn-primary" onClick={openCreate}>
                <Plus className="size-3" /> Create Pools
              </button>
              <button
                type="button"
                className="sn-btn"
                disabled={!selectedRow}
                onClick={() => {
                  if (selectedRow) {
                    setDialogErr(null);
                    setEditTarget(selectedRow);
                    setEditName(selectedRow.pool_name);
                    setEditWarn(String(selectedRow.warning_threshold));
                    setEditDepl(String(selectedRow.depletion_threshold));
                    setExpandPgIds([]);
                  }
                }}
              >
                <Settings2 className="size-3" /> Edit / Expand Pool
              </button>
              <button
                type="button"
                className="sn-btn sn-btn-danger"
                disabled={!selectedRow}
                onClick={() => { if (selectedRow) { setDialogErr(null); setDeleteTarget(selectedRow); } }}
              >
                <Trash2 className="size-3" /> Delete Pool
              </button>
            </>
          }
        />

        {activePool && (
          <div className="shrink-0 border border-[#b9bec5] bg-white p-2.5 text-[11px]">
            <div className="flex items-center justify-between border-b border-[#dcdfe4] pb-1.5 mb-2">
              <span className="font-semibold">
                {activePool.pool_name} (Pool {activePool.pool_id}) — Backing PGs:{" "}
                <span className="font-mono">{(activePool.backing_parity_group_ids ?? []).join(", ") || "Baseline"}</span> · {linkedLdevs.length} DP-VOL(s)
              </span>
              <button type="button" className="sn-link text-[10px]" onClick={() => navigate("ldevs")}>
                Open Logical Devices
              </button>
            </div>
            {linkedLdevs.length === 0 ? (
              <div className="text-[#8d949e]">No DP-VOL LDEVs currently assigned to this pool.</div>
            ) : (
              <div className="flex flex-wrap gap-1.5 max-h-20 overflow-y-auto sn-scrollbar">
                {linkedLdevs.map((l) => (
                  <span key={l.ldev_id} className="font-mono text-[10px] border border-[#c5c9cf] bg-[#f4f6f8] px-1.5 py-0.5">
                    {formatLdevSn(l.ldev_id)} · {l.ldev_name} ({formatBytesCompact(l.capacity_bytes)})
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Create Pool Wizard — PG-backed with auto capacity */}
      <WizardDialog
        open={createOpen}
        title="Create Pools (From Parity Groups)"
        currentStep={createStep}
        onStepChange={setCreateStep}
        onClose={() => setCreateOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[650px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/pools", {
              pool_id: Number(poolIdInput),
              pool_name: poolNameInput.trim(),
              pool_type: poolTypeInput,
              parity_group_ids: selectedPgIds,
              warning_threshold_pct: Number(warnPct),
              depletion_threshold_pct: Number(deplPct),
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Failed to create pool." });
              return;
            }
            recordTask({
              interface: "TRAINEE",
              operation: "Create Pool",
              target: `${poolNameInput} (ID:${poolIdInput})`,
              status: "Completed",
              message: `Type=${poolTypeInput}, PGs=[${selectedPgIds.join(", ")}], Usable=${formatBytesCompact(autoCalc.usable)}`,
            });
            pushToast("success", "Pool Created", `${poolNameInput} (${formatBytesCompact(autoCalc.usable)})`);
            await qc.invalidateQueries();
            setCreateOpen(false);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Pool & Parity Groups",
            canProceed: Boolean(poolNameInput.trim()) && selectedPgIds.length > 0,
            content: (
              <div className="space-y-2.5 text-[11px]">
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th className="w-36">Pool Type</th>
                      <td>
                        <select className="sn-select w-48" value={poolTypeInput} onChange={(e) => setPoolTypeInput(e.target.value as "DP" | "HTI")}>
                          <option value="DP">Dynamic Provisioning (HDP)</option>
                          <option value="HTI">Thin Image (HTI)</option>
                        </select>
                      </td>
                      <th className="w-28">Pool ID</th>
                      <td><input className="sn-input w-20 font-mono" type="number" min={0} max={127} value={poolIdInput} onChange={(e) => setPoolIdInput(e.target.value)} /></td>
                    </tr>
                    <tr>
                      <th>Pool Name</th>
                      <td><input className="sn-input w-48 font-mono" value={poolNameInput} onChange={(e) => setPoolNameInput(e.target.value)} /></td>
                      <th>Warn / Depl %</th>
                      <td className="flex items-center gap-1">
                        <input className="sn-input w-14 font-mono" type="number" value={warnPct} onChange={(e) => setWarnPct(e.target.value)} /> /
                        <input className="sn-input w-14 font-mono" type="number" value={deplPct} onChange={(e) => setDeplPct(e.target.value)} />
                      </td>
                    </tr>
                    <tr>
                      <th>Auto-Calculated Capacity</th>
                      <td colSpan={3} className="font-mono">
                        Selected PGs: <strong>{selectedPgIds.length}</strong> &nbsp;|&nbsp; Raw: <strong>{formatBytes(autoCalc.raw)}</strong> &nbsp;|&nbsp; Usable: <strong className="text-[#2d6e35]">{formatBytes(autoCalc.usable)}</strong>
                      </td>
                    </tr>
                  </tbody>
                </table>

                <div className="font-semibold">Select Eligible Parity Groups ({eligiblePgs.length} available)</div>
                <div className="max-h-44 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                  <table className="sn-table">
                    <thead>
                      <tr>
                        <th className="w-8"></th>
                        <th>Parity Group ID</th>
                        <th>RAID</th>
                        <th>Drive Type</th>
                        <th className="text-right">Raw</th>
                        <th className="text-right">Usable</th>
                      </tr>
                    </thead>
                    <tbody>
                      {eligiblePgs.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="text-center py-5 text-[#8d949e]">
                            No unassigned Parity Groups with free capacity. Create a Parity Group first on the Parity Groups page.
                          </td>
                        </tr>
                      ) : (
                        eligiblePgs.map((pg) => {
                          const checked = selectedPgIds.includes(pg.parity_group_id);
                          return (
                            <tr
                              key={pg.parity_group_id}
                              className={`cursor-pointer ${checked ? "sn-row-selected" : ""}`}
                              onClick={() =>
                                setSelectedPgIds((prev) =>
                                  checked ? prev.filter((x) => x !== pg.parity_group_id) : [...prev, pg.parity_group_id]
                                )
                              }
                            >
                              <td><input type="checkbox" checked={checked} readOnly /></td>
                              <td className="font-mono font-semibold">{pg.parity_group_id}</td>
                              <td className="font-mono">{pg.raid_level} {pg.layout ?? ""}</td>
                              <td className="font-mono">{pg.drive_type}</td>
                              <td className="text-right font-mono">{formatBytesCompact(pg.total_capacity_bytes)}</td>
                              <td className="text-right font-mono font-semibold text-[#2d6e35]">{formatBytesCompact(pg.available_capacity_bytes)}</td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            ),
          },
          {
            label: "Confirm",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-40">Pool ID / Name</th><td className="font-mono font-semibold">{poolIdInput} — {poolNameInput}</td></tr>
                  <tr><th>Pool Type</th><td className="font-mono">{poolTypeInput}</td></tr>
                  <tr><th>Backing Parity Groups</th><td className="font-mono">{selectedPgIds.join(", ")}</td></tr>
                  <tr><th>Total Usable Capacity</th><td className="font-mono text-[#2d6e35] font-semibold">{formatBytes(autoCalc.usable)}</td></tr>
                  <tr><th>Thresholds (Warn / Depl)</th><td className="font-mono">{warnPct}% / {deplPct}%</td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Edit / Expand Pool Dialog */}
      <WizardDialog
        open={Boolean(editTarget)}
        title={`Edit / Expand Pool — ${editTarget?.pool_name ?? ""}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setEditTarget(null)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[540px]"
        finishLabel="Apply Changes"
        onFinish={async () => {
          if (!editTarget) return;
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.put<{ success: boolean; error?: string }>(`/api/v1/trainee/pools/${editTarget.pool_id}`, {
              pool_name: editName.trim(),
              warning_threshold_pct: Number(editWarn),
              depletion_threshold_pct: Number(editDepl),
              add_parity_group_ids: expandPgIds,
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Update failed." });
              return;
            }
            pushToast("success", "Pool Updated", editName.trim());
            await qc.invalidateQueries();
            setEditTarget(null);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Settings & Expansion",
            content: (
              <div className="space-y-2.5 text-[11px]">
                <table className="sn-summary-table">
                  <tbody>
                    <tr><th className="w-36">Pool Name</th><td><input className="sn-input w-56 font-mono" value={editName} onChange={(e) => setEditName(e.target.value)} /></td></tr>
                    <tr><th>Warning %</th><td><input className="sn-input w-24 font-mono" type="number" value={editWarn} onChange={(e) => setEditWarn(e.target.value)} /></td></tr>
                    <tr><th>Depletion %</th><td><input className="sn-input w-24 font-mono" type="number" value={editDepl} onChange={(e) => setEditDepl(e.target.value)} /></td></tr>
                  </tbody>
                </table>
                {eligiblePgs.length > 0 && (
                  <div>
                    <div className="font-semibold mb-1">Optional: Expand Pool with Free Parity Group(s)</div>
                    <div className="space-y-1 border border-[#b9bec5] bg-white p-2 max-h-28 overflow-y-auto sn-scrollbar">
                      {eligiblePgs.map((pg) => (
                        <label key={pg.parity_group_id} className="flex items-center gap-2 cursor-pointer font-mono text-[10.5px]">
                          <input
                            type="checkbox"
                            checked={expandPgIds.includes(pg.parity_group_id)}
                            onChange={(e) =>
                              setExpandPgIds((prev) =>
                                e.target.checked ? [...prev, pg.parity_group_id] : prev.filter((x) => x !== pg.parity_group_id)
                              )
                            }
                          />
                          <span>{pg.parity_group_id} ({pg.raid_level}) — +{formatBytesCompact(pg.available_capacity_bytes)}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ),
          },
        ]}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Storage Pool"
        description="Deletes the pool and releases its backing parity groups if no DP-VOL LDEVs remain bound."
        targetLabel={deleteTarget ? `${deleteTarget.pool_name} (ID:${deleteTarget.pool_id})` : undefined}
        confirmLabel="Delete Pool"
        submitting={submitting}
        error={dialogErr}
        onCancel={() => { setDeleteTarget(null); setDialogErr(null); }}
        onConfirm={async () => {
          if (!deleteTarget) return;
          setSubmitting(true);
          try {
            const res = await traineeApi.delete<{ success: boolean; error?: string }>(`/api/v1/trainee/pools/${deleteTarget.pool_id}`);
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Cannot delete pool." });
              return;
            }
            pushToast("success", "Pool Deleted", deleteTarget.pool_name);
            setSelectedIds([]);
            setInspectPool(null);
            await qc.invalidateQueries();
            setDeleteTarget(null);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
      />
    </div>
  );
}
