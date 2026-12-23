import { useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Settings2, Trash2 } from "lucide-react";
import { useDrivesQuery, useHardwareQuery, useOverviewQuery, useStorageQuery } from "@/api/queries";
import { traineeApi } from "@/api/client";
import type { ParityGroup } from "@/api/types";
import { formatBytes, formatBytesCompact, nowTimeLabel } from "@/lib/format";
import { SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb } from "@/components/sn/StatusDot";
import { ConfirmDialog, WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

export function ParityGroupsPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, triggerAction, clearQuickAction } = useConsole();
  const overview = useOverviewQuery();
  const storage = useStorageQuery();
  const hw = useHardwareQuery();
  const drivesQuery = useDrivesQuery();

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [selectedPg, setSelectedPg] = useState<ParityGroup | null>(null);

  // Create PG Wizard
  const [createOpen, setCreateOpen] = useState(false);
  const [createStep, setCreateStep] = useState(0);
  const [pgIdInput, setPgIdInput] = useState("1-2");
  const [raidLevel, setRaidLevel] = useState("RAID6");
  const [layout, setLayout] = useState("6D+2P");
  const [pickedDrives, setPickedDrives] = useState<string[]>([]);
  const [clprId, setClprId] = useState("0");
  const [rgId, setRgId] = useState("0");

  // Edit PG Dialog
  const [editTarget, setEditTarget] = useState<ParityGroup | null>(null);
  const [editClpr, setEditClpr] = useState("0");
  const [editRg, setEditRg] = useState("0");
  const [editRaid, setEditRaid] = useState("RAID6");
  const [editLayout, setEditLayout] = useState("6D+2P");

  // Delete Confirm
  const [deleteTarget, setDeleteTarget] = useState<ParityGroup | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [dialogErr, setDialogErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  const raidLayouts = drivesQuery.data?.raid_layouts ?? {
    RAID6: { "6D+2P": 8, "14D+2P": 16 },
    RAID5: { "3D+1P": 4, "7D+1P": 8 },
    RAID1: { "2D+2D": 4, "4D+4D": 8 },
  };
  const availableDrives = useMemo(
    () => (drivesQuery.data?.drives ?? []).filter((d) => d.is_available),
    [drivesQuery.data]
  );
  const requiredCount = raidLayouts[raidLevel]?.[layout] ?? 8;

  const openCreate = () => {
    const existing = storage.data?.parity_groups ?? [];
    let nextNum = 2;
    while (existing.some((p) => p.parity_group_id === `1-${nextNum}`)) nextNum++;
    setPgIdInput(`1-${nextNum}`);
    setRaidLevel("RAID6");
    setLayout("6D+2P");
    setPickedDrives(availableDrives.slice(0, 8).map((d) => d.drive_id));
    setClprId("0");
    setRgId("0");
    setCreateStep(0);
    setDialogErr(null);
    setCreateOpen(true);
  };

  useEffect(() => {
    if (triggerAction === "create-pg") {
      clearQuickAction();
      openCreate();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [triggerAction, availableDrives.length]);

  const estimateCap = useMemo(() => {
    if (pickedDrives.length === 0) return { raw: 0, usable: 0 };
    const first = availableDrives.find((d) => d.drive_id === pickedDrives[0]);
    const unit = first?.capacity_bytes ?? 0;
    const raw = pickedDrives.length * unit;
    let dataDrives = pickedDrives.length;
    if (raidLevel === "RAID6") dataDrives = Math.max(0, pickedDrives.length - 2);
    else if (raidLevel === "RAID5") dataDrives = Math.max(0, pickedDrives.length - 1);
    else if (raidLevel === "RAID1") dataDrives = Math.floor(pickedDrives.length / 2);
    return { raw, usable: dataDrives * unit };
  }, [pickedDrives, availableDrives, raidLevel]);

  if (storage.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Parity Groups" breadcrumbs={["VSP 5600", "Parity Groups"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (storage.isError || !storage.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Parity Groups" breadcrumbs={["VSP 5600", "Parity Groups"]} onRefresh={() => void storage.refetch()} />
        <StateMessage kind="error" onRetry={() => void storage.refetch()} />
      </div>
    );
  }

  const pgs = storage.data.parity_groups;
  const active = selectedPg ?? pgs[0] ?? null;
  const selectedRow = selectedIds.length === 1 ? pgs.find((p) => p.parity_group_id === selectedIds[0]) ?? null : null;
  const memberDrives = (hw.data?.components ?? []).filter(
    (c) => c.component_type === "DRIVE" && active && c.details?.parity_group_id === active.parity_group_id
  );
  const usedDrivesCount = (drivesQuery.data?.drives ?? []).filter((d) => d.parity_group_id !== null).length;

  const columns: GridColumn<ParityGroup>[] = [
    {
      key: "parity_group_id",
      header: "Parity Group ID",
      sortable: true,
      render: (r) => (
        <button type="button" className="sn-link font-mono font-semibold" onClick={(e) => { e.stopPropagation(); setSelectedPg(r); }}>
          {r.parity_group_id}
        </button>
      ),
    },
    { key: "status", header: "Status", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "raid_level", header: "RAID Level", sortable: true, render: (r) => <span className="font-mono">{r.raid_level}{r.layout ? ` (${r.layout})` : ""}</span> },
    { key: "drive_type", header: "Drive Type", sortable: true, render: (r) => <span className="font-mono">{r.drive_type}</span> },
    { key: "drive_count", header: "Drives", align: "right", sortable: true, render: (r) => <span className="font-mono">{r.drive_count}</span> },
    { key: "clpr_id", header: "CLPR", width: "68px", align: "center", render: (r) => <span className="font-mono">{r.clpr_id ?? 0}</span> },
    { key: "total_capacity_bytes", header: "Total Raw Capacity", align: "right", sortable: true, render: (r) => <span className="font-mono">{formatBytes(r.total_capacity_bytes)}</span> },
    { key: "available_capacity_bytes", header: "Available (Usable)", align: "right", sortable: true, render: (r) => <span className="font-mono">{formatBytes(r.available_capacity_bytes)}</span> },
    { key: "bound_ldev_count", header: "Bound Vols", width: "86px", align: "right", render: (r) => <span className="font-mono">{r.bound_ldev_count ?? 0}</span> },
  ];

  const totalRaw = pgs.reduce((a, g) => a + g.total_capacity_bytes, 0);
  const totalAvail = pgs.reduce((a, g) => a + g.available_capacity_bytes, 0);

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Parity Groups"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Parity Groups"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => { void storage.refetch(); void drivesQuery.refetch(); void hw.refetch(); }}
        refreshing={storage.isFetching || drivesQuery.isFetching}
      />
      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-36">Parity Groups</th>
              <td className="font-mono w-20">{pgs.length}</td>
              <th className="w-32">Assigned Drives</th>
              <td className="font-mono w-24">{usedDrivesCount} / {drivesQuery.data?.total ?? 0}</td>
              <th className="w-36">Available Drives</th>
              <td className="font-mono w-20 text-[#2d6e35] font-semibold">{availableDrives.length}</td>
              <th className="w-36">Total Raw</th>
              <td className="font-mono w-28">{formatBytesCompact(totalRaw)}</td>
              <th className="w-36">Usable Free</th>
              <td className="font-mono font-semibold">{formatBytesCompact(totalAvail)}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2">
        <DataGrid
          data={pgs}
          columns={columns}
          getRowId={(r) => r.parity_group_id}
          selectable
          selectedIds={selectedIds}
          onSelectionChange={setSelectedIds}
          onRowClick={(r) => setSelectedPg(r)}
          activeRowId={active?.parity_group_id ?? null}
          filterText={(r) => `${r.parity_group_id} ${r.raid_level} ${r.layout ?? ""} ${r.drive_type} ${r.status}`}
          toolbar={
            <>
              <button type="button" className="sn-btn sn-btn-primary" onClick={openCreate}>
                <Plus className="size-3" /> Create Parity Group
              </button>
              <button
                type="button"
                className="sn-btn"
                disabled={!selectedRow}
                onClick={() => {
                  if (selectedRow) {
                    setDialogErr(null);
                    setEditTarget(selectedRow);
                    setEditClpr(String(selectedRow.clpr_id ?? 0));
                    setEditRg(String(selectedRow.resource_group_id ?? 0));
                    setEditRaid(selectedRow.raid_level);
                    setEditLayout(selectedRow.layout || "6D+2P");
                  }
                }}
              >
                <Settings2 className="size-3" /> Edit Parity Group
              </button>
              <button
                type="button"
                className="sn-btn sn-btn-danger"
                disabled={!selectedRow}
                onClick={() => { if (selectedRow) { setDialogErr(null); setDeleteTarget(selectedRow); } }}
              >
                <Trash2 className="size-3" /> Delete Parity Group
              </button>
            </>
          }
        />

        {active && (
          <div className="shrink-0 border border-[#b9bec5] bg-white p-2.5 text-[11px]">
            <div className="flex items-center justify-between border-b border-[#dcdfe4] pb-1 mb-2">
              <span className="font-semibold">
                Drive Membership — Parity Group {active.parity_group_id} ({memberDrives.length} assigned · {active.raid_level} {active.layout ?? ""})
              </span>
              <span className="text-[10px] text-[#5b626c]">
                Drives assigned to another parity group cannot be reused (enforced by backend).
              </span>
            </div>
            {memberDrives.length === 0 ? (
              <div className="text-[#8d949e]">No drive membership records matched for this parity group.</div>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {memberDrives.map((d) => (
                  <span key={d.component_id} className="inline-flex items-center gap-1.5 border border-[#c5c9cf] bg-[#f4f6f8] px-2 py-0.5 font-mono text-[10px]">
                    <StatusOrb status={d.status} compact label="" />
                    <span>{d.component_id}</span>
                    <span className="text-[#5b626c]">({d.slot_id})</span>
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Create Parity Group Wizard */}
      <WizardDialog
        open={createOpen}
        title="Create Parity Group"
        currentStep={createStep}
        onStepChange={setCreateStep}
        onClose={() => setCreateOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[700px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/parity-groups", {
              pg_id: pgIdInput.trim(),
              raid_level: raidLevel,
              layout,
              drive_ids: pickedDrives,
              clpr_id: Number(clprId),
              resource_group_id: Number(rgId),
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Parity group creation rejected." });
              return;
            }
            recordTask({
              interface: "TRAINEE",
              operation: "Create Parity Group",
              target: pgIdInput.trim(),
              status: "Completed",
              message: `${raidLevel} (${layout}), ${pickedDrives.length} drives, usable ${formatBytesCompact(estimateCap.usable)}`,
            });
            pushToast("success", "Parity Group Created", `${pgIdInput.trim()} (${raidLevel} ${layout})`);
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
            label: "RAID & Drives",
            canProceed: Boolean(pgIdInput.trim()) && pickedDrives.length === requiredCount,
            content: (
              <div className="space-y-2.5 text-[11px]">
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th className="w-36">Parity Group ID</th>
                      <td><input className="sn-input w-28 font-mono" value={pgIdInput} onChange={(e) => setPgIdInput(e.target.value)} placeholder="1-2" /></td>
                      <th className="w-28">CLPR</th>
                      <td><input className="sn-input w-20 font-mono" type="number" min={0} max={31} value={clprId} onChange={(e) => setClprId(e.target.value)} /></td>
                    </tr>
                    <tr>
                      <th>RAID Level</th>
                      <td>
                        <select
                          className="sn-select w-28"
                          value={raidLevel}
                          onChange={(e) => {
                            const lvl = e.target.value;
                            setRaidLevel(lvl);
                            const firstLayout = Object.keys(raidLayouts[lvl] ?? {})[0] ?? "6D+2P";
                            setLayout(firstLayout);
                            setPickedDrives(availableDrives.slice(0, raidLayouts[lvl]?.[firstLayout] ?? 4).map((d) => d.drive_id));
                          }}
                        >
                          {Object.keys(raidLayouts).map((lvl) => <option key={lvl} value={lvl}>{lvl}</option>)}
                        </select>
                      </td>
                      <th>RAID Layout</th>
                      <td>
                        <select
                          className="sn-select w-28 font-mono"
                          value={layout}
                          onChange={(e) => {
                            const lay = e.target.value;
                            setLayout(lay);
                            setPickedDrives(availableDrives.slice(0, raidLayouts[raidLevel]?.[lay] ?? 4).map((d) => d.drive_id));
                          }}
                        >
                          {Object.keys(raidLayouts[raidLevel] ?? {}).map((lay) => (
                            <option key={lay} value={lay}>{lay} ({raidLayouts[raidLevel][lay]} drives)</option>
                          ))}
                        </select>
                      </td>
                    </tr>
                    <tr>
                      <th>Calculated Capacity</th>
                      <td colSpan={3} className="font-mono">
                        Raw: <strong>{formatBytes(estimateCap.raw)}</strong> &nbsp;|&nbsp; Usable: <strong className="text-[#2d6e35]">{formatBytes(estimateCap.usable)}</strong>
                        &nbsp; (Selected: {pickedDrives.length} / {requiredCount})
                      </td>
                    </tr>
                  </tbody>
                </table>

                <div className="flex items-center justify-between">
                  <span className="font-semibold">Available Unassigned Drives ({availableDrives.length})</span>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      className="sn-btn-light text-[10px]"
                      onClick={() => setPickedDrives(availableDrives.slice(0, requiredCount).map((d) => d.drive_id))}
                    >
                      Auto-select next {requiredCount}
                    </button>
                    <button type="button" className="sn-btn-light text-[10px]" onClick={() => setPickedDrives([])}>
                      Clear
                    </button>
                  </div>
                </div>

                <div className="max-h-48 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                  <table className="sn-table">
                    <thead>
                      <tr>
                        <th className="w-8"></th>
                        <th>Drive ID</th>
                        <th>Box / Slot</th>
                        <th>Family</th>
                        <th className="text-right">Capacity</th>
                      </tr>
                    </thead>
                    <tbody>
                      {availableDrives.length === 0 ? (
                        <tr><td colSpan={5} className="text-center py-6 text-[#8d949e]">No unassigned healthy drives available.</td></tr>
                      ) : (
                        availableDrives.map((d) => {
                          const checked = pickedDrives.includes(d.drive_id);
                          return (
                            <tr
                              key={d.drive_id}
                              className={`cursor-pointer ${checked ? "sn-row-selected" : ""}`}
                              onClick={() => {
                                setPickedDrives((prev) =>
                                  checked ? prev.filter((x) => x !== d.drive_id) : [...prev, d.drive_id]
                                );
                              }}
                            >
                              <td><input type="checkbox" checked={checked} readOnly /></td>
                              <td className="font-mono font-semibold">{d.drive_id}</td>
                              <td className="font-mono text-[10px]">{d.box_id} / Slot {d.slot_number}</td>
                              <td className="font-mono">{d.family}</td>
                              <td className="text-right font-mono">{formatBytesCompact(d.capacity_bytes)}</td>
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
              <div className="space-y-2 text-[11px]">
                <p className="text-[#454b54]">Review parity group settings and click <strong>Apply</strong> to commit to canonical state.</p>
                <table className="sn-summary-table">
                  <tbody>
                    <tr><th className="w-40">Parity Group ID</th><td className="font-mono font-semibold">{pgIdInput}</td></tr>
                    <tr><th>RAID Level / Layout</th><td className="font-mono">{raidLevel} ({layout})</td></tr>
                    <tr><th>CLPR / Resource Group</th><td className="font-mono">CLPR {clprId} / RG {rgId}</td></tr>
                    <tr><th>Estimated Raw / Usable</th><td className="font-mono">{formatBytes(estimateCap.raw)} / {formatBytes(estimateCap.usable)}</td></tr>
                    <tr><th>Selected Drives ({pickedDrives.length})</th><td className="font-mono text-[10px]">{pickedDrives.join(", ")}</td></tr>
                  </tbody>
                </table>
              </div>
            ),
          },
        ]}
      />

      {/* Edit PG Dialog */}
      <WizardDialog
        open={Boolean(editTarget)}
        title={`Edit Parity Group — ${editTarget?.parity_group_id ?? ""}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setEditTarget(null)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[460px]"
        finishLabel="Apply Changes"
        onFinish={async () => {
          if (!editTarget) return;
          setSubmitting(true);
          setDialogErr(null);
          try {
            const payload: Record<string, unknown> = {
              clpr_id: Number(editClpr),
              resource_group_id: Number(editRg),
            };
            if ((editTarget.bound_ldev_count ?? 0) === 0 && (editRaid !== editTarget.raid_level || editLayout !== (editTarget.layout || ""))) {
              payload.raid_level = editRaid;
              payload.layout = editLayout;
            }
            const res = await traineeApi.put<{ success: boolean; error?: string }>(
              `/api/v1/trainee/parity-groups/${encodeURIComponent(editTarget.parity_group_id)}`,
              payload
            );
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Failed to update parity group." });
              return;
            }
            pushToast("success", "Parity Group Updated", editTarget.parity_group_id);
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
            label: "Configuration",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-36">Parity Group ID</th><td className="font-mono font-semibold">{editTarget?.parity_group_id}</td></tr>
                  <tr><th>CLPR (0–31)</th><td><input className="sn-input w-24 font-mono" type="number" min={0} max={31} value={editClpr} onChange={(e) => setEditClpr(e.target.value)} /></td></tr>
                  <tr><th>Resource Group</th><td><input className="sn-input w-24 font-mono" type="number" min={0} value={editRg} onChange={(e) => setEditRg(e.target.value)} /></td></tr>
                  {(editTarget?.bound_ldev_count ?? 0) > 0 && (
                    <tr><td colSpan={2} className="text-[10px] text-[#594318] bg-[#fdf9ef]">RAID layout cannot be changed while bound to pools or LDEVs.</td></tr>
                  )}
                </tbody>
              </table>
            ),
          },
        ]}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Parity Group"
        description="Removes the parity group and releases its physical drives back to unassigned status. Blocked if any pool or LDEV depends on it."
        targetLabel={deleteTarget?.parity_group_id}
        confirmLabel="Delete Parity Group"
        submitting={submitting}
        error={dialogErr}
        onCancel={() => { setDeleteTarget(null); setDialogErr(null); }}
        onConfirm={async () => {
          if (!deleteTarget) return;
          setSubmitting(true);
          try {
            const res = await traineeApi.delete<{ success: boolean; error?: string }>(
              `/api/v1/trainee/parity-groups/${encodeURIComponent(deleteTarget.parity_group_id)}`
            );
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Cannot delete parity group." });
              return;
            }
            pushToast("success", "Parity Group Deleted", deleteTarget.parity_group_id);
            setSelectedIds([]);
            setSelectedPg(null);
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
