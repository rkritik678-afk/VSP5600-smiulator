import { useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, Expand, Info, Cable, Unlink, ChevronDown, ChevronRight } from "lucide-react";
import {
  useHostsQuery,
  useOverviewQuery,
  useRemotePairsQuery,
  useSiPairsQuery,
  useSnapshotsQuery,
  useStorageQuery,
} from "@/api/queries";
import { traineeApi } from "@/api/client";
import type { LdevRecord } from "@/api/types";
import { formatBytes, formatLdevHex, formatLdevSn, nowTimeLabel } from "@/lib/format";
import { SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";
import { ConfirmDialog, WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

export function LdevsPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, triggerAction, clearQuickAction, navigate } = useConsole();
  const overview = useOverviewQuery();
  const storage = useStorageQuery();
  const hosts = useHostsQuery();
  const siPairs = useSiPairsQuery();
  const tiSnaps = useSnapshotsQuery();
  const remotePairs = useRemotePairsQuery();

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [inspectLdev, setInspectLdev] = useState<LdevRecord | null>(null);

  // Create LDEVs wizard (SOP PDF pp.10-13)
  const [createOpen, setCreateOpen] = useState(false);
  const [createStep, setCreateStep] = useState(0);
  const [provType, setProvType] = useState<"DP" | "BASIC">("DP");
  const [poolIdInput, setPoolIdInput] = useState("0");
  const [pgIdInput, setPgIdInput] = useState("1-1");
  const [capValue, setCapValue] = useState("10");
  const [capUnit, setCapUnit] = useState<"Block" | "MB" | "GB" | "TB">("GB");
  const [batchCount, setBatchCount] = useState("1");
  const [namePrefix, setNamePrefix] = useState("VOL_");
  const [initialNum, setInitialNum] = useState("01");
  const [showOptions, setShowOptions] = useState(false);
  const [initLdevIdHex, setInitLdevIdHex] = useState("");
  const [interval, setInterval] = useState("0");
  const [clprId, setClprId] = useState("0");

  // Expand V-VOL wizard (SOP PDF pp.14-18)
  const [extendTarget, setExtendTarget] = useState<LdevRecord | null>(null);
  const [extendStep, setExtendStep] = useState(0);
  const [extendMode, setExtendMode] = useState<"additional" | "total">("additional");
  const [extendVal, setExtendVal] = useState("10");
  const [extendUnit, setExtendUnit] = useState<"GB" | "TB">("GB");

  // Delete LDEVs confirm (SOP PDF pp.18-20)
  const [deleteTargets, setDeleteTargets] = useState<LdevRecord[]>([]);

  // 4-step Add LUN Paths wizard (SOP PDF pp.21-25)
  const [lunOpen, setLunOpen] = useState(false);
  const [lunStep, setLunStep] = useState(0);
  const [lunLdevIds, setLunLdevIds] = useState<number[]>([]);
  const [lunHgKeys, setLunHgKeys] = useState<string[]>([]);
  const [lunIdOverrides, setLunIdOverrides] = useState<Record<string, string>>({});

  // Delete LUN Paths dialog (SOP PDF pp.26-28)
  const [unmapOpen, setUnmapOpen] = useState(false);
  const [deleteAllPaths, setDeleteAllPaths] = useState(false);
  const [unmapSelectedKeys, setUnmapSelectedKeys] = useState<string[]>([]);

  const [submitting, setSubmitting] = useState(false);
  const [dialogErr, setDialogErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  useEffect(() => {
    if (triggerAction === "create-ldev") {
      clearQuickAction();
      openCreateWizard();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [triggerAction]);

  const openCreateWizard = () => {
    setProvType("DP");
    setPoolIdInput(String(storage.data?.pools[0]?.pool_id ?? 0));
    setPgIdInput(storage.data?.parity_groups[0]?.parity_group_id ?? "1-1");
    setCapValue("10");
    setCapUnit("GB");
    setBatchCount("1");
    setNamePrefix("APP_VOL_");
    setInitialNum("01");
    setInitLdevIdHex("");
    setInterval("0");
    setClprId("0");
    setShowOptions(false);
    setCreateStep(0);
    setDialogErr(null);
    setCreateOpen(true);
  };

  // Real mapped host paths per LDEV
  const hostPathsByLdev = useMemo(() => {
    const map: Record<number, Array<{ key: string; port_id: string; hg_id: number; hg_name: string; lun_id: number }>> = {};
    for (const hg of hosts.data ?? []) {
      for (const m of hg.lun_mappings ?? []) {
        if (!map[m.ldev_id]) map[m.ldev_id] = [];
        map[m.ldev_id].push({
          key: `${hg.port_id}:${hg.host_group_id}:${m.lun_id}`,
          port_id: hg.port_id,
          hg_id: hg.host_group_id,
          hg_name: hg.host_group_name,
          lun_id: m.lun_id,
        });
      }
    }
    return map;
  }, [hosts.data]);

  const selectedRows = useMemo(
    () => (storage.data?.ldevs ?? []).filter((l) => selectedIds.includes(String(l.ldev_id))),
    [storage.data, selectedIds]
  );

  const proposedMappings = useMemo(() => {
    const list: Array<{ key: string; ldev_id: number; port_id: string; hg_id: number; hg_name: string }> = [];
    for (const lid of lunLdevIds) {
      for (const hgk of lunHgKeys) {
        const [port_id, hgStr] = hgk.split(":");
        const hg = (hosts.data ?? []).find((x) => x.port_id === port_id && x.host_group_id === Number(hgStr));
        list.push({ key: `${lid}|${hgk}`, ldev_id: lid, port_id, hg_id: Number(hgStr), hg_name: hg?.host_group_name ?? hgk });
      }
    }
    return list;
  }, [lunLdevIds, lunHgKeys, hosts.data]);

  const pathsForSelectedLdevs = useMemo(() => {
    const list: Array<{ key: string; ldev_id: number; port_id: string; hg_id: number; hg_name: string; lun_id: number }> = [];
    for (const row of selectedRows) {
      for (const p of hostPathsByLdev[row.ldev_id] ?? []) {
        list.push({ ...p, ldev_id: row.ldev_id });
      }
    }
    return list;
  }, [selectedRows, hostPathsByLdev]);

  if (storage.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Logical Devices" breadcrumbs={["VSP 5600", "Logical Devices"]} />
        <StateMessage kind="loading" message="Querying LDEVs from backend..." />
      </div>
    );
  }
  if (storage.isError || !storage.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Logical Devices" breadcrumbs={["VSP 5600", "Logical Devices"]} onRefresh={() => void storage.refetch()} />
        <StateMessage kind="error" onRetry={() => void storage.refetch()} />
      </div>
    );
  }

  const ldevs = storage.data.ldevs.filter((l) => !l.is_pool_vol);
  const normalCount = ldevs.filter((l) => l.status === "NML").length;
  const blockedCount = ldevs.filter((l) => l.status !== "NML").length;
  const extCount = ldevs.filter((l) => l.is_external).length;
  const mappedCount = ldevs.filter((l) => (hostPathsByLdev[l.ldev_id] ?? []).length > 0).length;

  const columns: GridColumn<LdevRecord>[] = [
    {
      key: "ldev_id",
      header: "LDEV ID",
      width: "92px",
      sortable: true,
      sortValue: (r) => r.ldev_id,
      render: (r) => (
        <button type="button" className="sn-link font-mono font-semibold" onClick={(e) => { e.stopPropagation(); setInspectLdev(r); }}>
          {formatLdevSn(r.ldev_id)}
        </button>
      ),
    },
    { key: "hex", header: "Hex", width: "68px", render: (r) => <span className="font-mono text-[10px]">{formatLdevHex(r.ldev_id)}</span> },
    { key: "ldev_name", header: "LDEV Name", sortable: true, render: (r) => <span className="font-medium">{r.ldev_name || "—"}</span> },
    {
      key: "status",
      header: "Status",
      width: "88px",
      sortable: true,
      render: (r) => <StatusOrb status={r.status} label={r.status === "NML" ? "Normal" : r.status === "BLK" ? "Blocked" : r.status} />,
    },
    { key: "capacity_bytes", header: "Capacity", width: "92px", align: "right", sortable: true, render: (r) => <span className="font-mono">{formatBytes(r.capacity_bytes)}</span> },
    {
      key: "paths",
      header: "Paths",
      width: "60px",
      align: "right",
      sortable: true,
      sortValue: (r) => (hostPathsByLdev[r.ldev_id] ?? []).length,
      render: (r) => {
        const cnt = (hostPathsByLdev[r.ldev_id] ?? []).length;
        return <span className={`font-mono ${cnt > 0 ? "text-[#2d6e35] font-semibold" : "text-[#8d949e]"}`}>{cnt}</span>;
      },
    },
    {
      key: "provisioning",
      header: "Provisioning",
      width: "95px",
      render: (r) => (
        <span>{r.is_external ? "External" : r.pool_id !== null && r.pool_id !== undefined ? "DP-VOL" : "Basic"}</span>
      ),
    },
    {
      key: "attribute",
      header: "Attribute",
      width: "96px",
      render: (r) => (r.is_command_device ? <StatusPill status="CMD DEV" tone="info" /> : r.is_external ? <StatusPill status="UVM EXT" tone="warning" /> : <span>—</span>),
    },
    {
      key: "pool_id",
      header: "Pool / ExG",
      sortable: true,
      render: (r) => {
        if (r.is_external) return <span className="font-mono text-[#8f6b32]">{r.parity_group_id || "EXT"}</span>;
        if (r.pool_id === null || r.pool_id === undefined) return <span className="font-mono">{r.parity_group_id || "—"}</span>;
        const pool = storage.data!.pools.find((p) => p.pool_id === r.pool_id);
        return (
          <button type="button" className="sn-link font-mono" onClick={(e) => { e.stopPropagation(); navigate("pools", { poolId: r.pool_id! }); }}>
            {pool ? `${pool.pool_name}(${pool.pool_id})` : `Pool(${r.pool_id})`}
          </button>
        );
      },
    },
    { key: "emulation_type", header: "Emulation", width: "80px", render: (r) => <span className="font-mono">{r.emulation_type}</span> },
  ];

  const relatedRepl = inspectLdev
    ? [
        ...(siPairs.data ?? []).filter((p) => p.pvolLdevId === inspectLdev.ldev_id || p.svolLdevId === inspectLdev.ldev_id).map((p) => `SI ${p.localCopyPairId} (${p.status})`),
        ...(tiSnaps.data ?? []).filter((p) => p.pvolLdevId === inspectLdev.ldev_id || p.svolLdevId === inspectLdev.ldev_id).map((p) => `TI #${p.snapshotId} (${p.status})`),
        ...(remotePairs.data ?? []).filter((p) => p.pvolLdevId === inspectLdev.ldev_id || p.svolLdevId === inspectLdev.ldev_id).map((p) => `${p.copyType} ${p.remoteMirrorCopyPairId} (${p.status})`),
      ]
    : [];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Logical Devices"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Logical Devices"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => { void storage.refetch(); void hosts.refetch(); }}
        refreshing={storage.isFetching}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-36" rowSpan={2}>Number of LDEVs</th>
              <th className="w-28">Normal</th><td className="font-mono w-20">{normalCount}</td>
              <th className="w-32">Mapped to Host</th><td className="font-mono w-20 text-[#2d6e35] font-semibold">{mappedCount}</td>
              <th className="w-32">External (UVM)</th><td className="font-mono">{extCount}</td>
            </tr>
            <tr>
              <th>Blocked / Warn</th><td className={`font-mono ${blockedCount > 0 ? "text-[#a81c1c] font-semibold" : ""}`}>{blockedCount}</td>
              <th>Unmapped</th><td className="font-mono">{ldevs.length - mappedCount}</td>
              <th>Total Defined</th><td className="font-mono font-semibold">{ldevs.length}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2">
        <div className="flex items-center px-2 py-0.5 bg-[#3d4045] text-white text-[11px] font-semibold border border-[#2b2e32] border-b-0 w-fit rounded-t-[2px] -mb-2 z-10">
          LDEVs
        </div>
        <DataGrid
          data={ldevs}
          columns={columns}
          getRowId={(r) => String(r.ldev_id)}
          selectable
          selectedIds={selectedIds}
          onSelectionChange={setSelectedIds}
          onRowClick={(r) => setInspectLdev(r)}
          activeRowId={inspectLdev ? String(inspectLdev.ldev_id) : null}
          filterText={(r) => `${formatLdevSn(r.ldev_id)} ${formatLdevHex(r.ldev_id)} ${r.ldev_name ?? ""} ${r.status} ${r.emulation_type} ${r.pool_id ?? ""}`}
          toolbar={
            <>
              <button type="button" className="sn-btn sn-btn-primary" onClick={openCreateWizard}>
                <Plus className="size-3" /> Create LDEVs
              </button>
              <button
                type="button"
                className="sn-btn"
                onClick={() => {
                  setDialogErr(null);
                  setLunLdevIds(selectedRows.map((r) => r.ldev_id));
                  setLunHgKeys([]);
                  setLunIdOverrides({});
                  setLunStep(0);
                  setLunOpen(true);
                }}
              >
                <Cable className="size-3" /> Add LUN Paths
              </button>
              <button
                type="button"
                className="sn-btn"
                disabled={selectedRows.length !== 1 || selectedRows[0].is_external}
                onClick={() => {
                  if (selectedRows.length === 1) {
                    setDialogErr(null);
                    setExtendTarget(selectedRows[0]);
                    setExtendMode("additional");
                    setExtendVal("10");
                    setExtendUnit("GB");
                    setExtendStep(0);
                  }
                }}
              >
                <Expand className="size-3" /> Expand V-VOL
              </button>
              <button
                type="button"
                className="sn-btn"
                disabled={pathsForSelectedLdevs.length === 0}
                onClick={() => {
                  setDialogErr(null);
                  setDeleteAllPaths(false);
                  setUnmapSelectedKeys(pathsForSelectedLdevs.map((p) => p.key));
                  setUnmapOpen(true);
                }}
              >
                <Unlink className="size-3" /> Delete LUN Paths
              </button>
              <button
                type="button"
                className="sn-btn sn-btn-danger"
                disabled={selectedRows.length === 0}
                onClick={() => { setDialogErr(null); setDeleteTargets(selectedRows); }}
              >
                <Trash2 className="size-3" /> Delete LDEVs
              </button>
            </>
          }
        />

        {inspectLdev && (
          <div className="shrink-0 border border-[#b9bec5] bg-white p-2.5 text-[11px] grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <div className="flex items-center gap-1 font-semibold mb-1"><Info className="size-3.5 text-[#1f5fb8]" /> LDEV {formatLdevSn(inspectLdev.ldev_id)} ({inspectLdev.ldev_name})</div>
              <div className="font-mono text-[10px] space-y-0.5 text-[#3e434a]">
                <div>Capacity: {formatBytes(inspectLdev.capacity_bytes)} ({inspectLdev.capacity_blocks.toLocaleString()} blocks)</div>
                <div>Emulation: {inspectLdev.emulation_type} | CLPR: {inspectLdev.clpr_id ?? 0}</div>
                <div>Backing: {inspectLdev.is_external ? `External (UVM ${inspectLdev.external_mapping_id})` : inspectLdev.pool_id !== null && inspectLdev.pool_id !== undefined ? `Pool ${inspectLdev.pool_id}` : `PG ${inspectLdev.parity_group_id}`}</div>
              </div>
            </div>
            <div>
              <div className="font-semibold mb-1">Host Visibility / LUN Paths ({(hostPathsByLdev[inspectLdev.ldev_id] ?? []).length})</div>
              {(hostPathsByLdev[inspectLdev.ldev_id] ?? []).length === 0 ? (
                <div className="text-[#8d949e] text-[10px]">Unmapped — not currently presented to any host.</div>
              ) : (
                <div className="flex flex-wrap gap-1">
                  {(hostPathsByLdev[inspectLdev.ldev_id] ?? []).map((p) => (
                    <span key={p.key} className="font-mono text-[10px] border border-[#a5cca9] bg-[#eef8ef] px-1.5 py-0.5">
                      {p.port_id}:{p.hg_id} ({p.hg_name}) LUN {p.lun_id}
                    </span>
                  ))}
                </div>
              )}
            </div>
            <div>
              <div className="font-semibold mb-1">Replication Relationships ({relatedRepl.length})</div>
              {relatedRepl.length === 0 ? (
                <div className="text-[#8d949e] text-[10px]">No active replication pairs.</div>
              ) : (
                <div className="flex flex-wrap gap-1">
                  {relatedRepl.map((r) => (
                    <span key={r} className="font-mono text-[10px] border border-[#b6c8e0] bg-[#eef4fc] px-1.5 py-0.5">{r}</span>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Create LDEVs Wizard (SOP PDF pp.10-13) */}
      <WizardDialog
        open={createOpen}
        title="Create LDEVs"
        currentStep={createStep}
        onStepChange={setCreateStep}
        onClose={() => setCreateOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[660px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const payload: Record<string, unknown> = {
              provisioning_type: provType,
              pool_id: provType === "DP" ? Number(poolIdInput) : null,
              parity_group_id: provType === "BASIC" ? pgIdInput : null,
              capacity_value: Number(capValue),
              capacity_unit: capUnit,
              count: Number(batchCount),
              name_prefix: namePrefix,
              initial_number: initialNum,
              interval: Number(interval),
              clpr_id: Number(clprId),
            };
            if (initLdevIdHex.trim()) {
              payload.initial_ldev_id = parseInt(initLdevIdHex.replace(/[:x]/gi, ""), 16);
            }
            const res = await traineeApi.post<{ success: boolean; created?: Array<{ ldev_hex: string; name: string }>; error?: string }>(
              "/api/v1/trainee/ldevs/create",
              payload
            );
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "LDEV creation failed." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: "Create LDEVs", target: `${res.created?.length ?? batchCount} LDEV(s)`, status: "Completed", message: `${capValue} ${capUnit} each (${provType})` });
            pushToast("success", "LDEVs Created", `Created ${res.created?.length ?? 1} volume(s).`);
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
            label: "Create LDEVs",
            canProceed: Number(capValue) > 0 && Number(batchCount) >= 1,
            content: (
              <div className="space-y-2 text-[11px]">
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th className="w-40">Provisioning Type</th>
                      <td>
                        <select className="sn-select w-56" value={provType} onChange={(e) => setProvType(e.target.value as "DP" | "BASIC")}>
                          <option value="DP">Dynamic Provisioning (DP-VOL)</option>
                          <option value="BASIC">Basic (Parity Group)</option>
                        </select>
                      </td>
                    </tr>
                    {provType === "DP" ? (
                      <tr>
                        <th>Pool Selection</th>
                        <td>
                          <select className="sn-select w-64 font-mono" value={poolIdInput} onChange={(e) => setPoolIdInput(e.target.value)}>
                            {storage.data.pools.map((p) => (
                              <option key={p.pool_id} value={p.pool_id}>{p.pool_name} (ID:{p.pool_id}) — Free {formatBytes(Math.max(0, p.total_capacity_bytes - p.used_capacity_bytes))}</option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    ) : (
                      <tr>
                        <th>Parity Group</th>
                        <td>
                          <select className="sn-select w-64 font-mono" value={pgIdInput} onChange={(e) => setPgIdInput(e.target.value)}>
                            {storage.data.parity_groups.map((pg) => (
                              <option key={pg.parity_group_id} value={pg.parity_group_id}>{pg.parity_group_id} ({pg.raid_level}) — Avail {formatBytes(pg.available_capacity_bytes)}</option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    )}
                    <tr>
                      <th>LDEV Capacity</th>
                      <td className="flex items-center gap-1.5">
                        <input className="sn-input w-28 font-mono" type="number" step="0.01" min="0.01" value={capValue} onChange={(e) => setCapValue(e.target.value)} />
                        <select className="sn-select w-24" value={capUnit} onChange={(e) => setCapUnit(e.target.value as "Block" | "MB" | "GB" | "TB")}>
                          <option value="Block">Block</option>
                          <option value="MB">MB</option>
                          <option value="GB">GB</option>
                          <option value="TB">TB</option>
                        </select>
                      </td>
                    </tr>
                    <tr>
                      <th>Number of LDEVs</th>
                      <td><input className="sn-input w-24 font-mono" type="number" min={1} max={128} value={batchCount} onChange={(e) => setBatchCount(e.target.value)} /></td>
                    </tr>
                    <tr>
                      <th>LDEV Name</th>
                      <td className="flex items-center gap-2">
                        <label className="inline-flex items-center gap-1">Prefix: <input className="sn-input w-36 font-mono" value={namePrefix} onChange={(e) => setNamePrefix(e.target.value)} /></label>
                        <label className="inline-flex items-center gap-1">Initial #: <input className="sn-input w-20 font-mono" value={initialNum} onChange={(e) => setInitialNum(e.target.value)} placeholder="01" /></label>
                      </td>
                    </tr>
                  </tbody>
                </table>

                <button type="button" className="sn-btn-light text-[10.5px]" onClick={() => setShowOptions((v) => !v)}>
                  {showOptions ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />} Options (Initial LDEV ID, Interval, CLPR)
                </button>
                {showOptions && (
                  <table className="sn-summary-table">
                    <tbody>
                      <tr><th className="w-40">Initial LDEV ID (hex)</th><td><input className="sn-input w-28 font-mono" value={initLdevIdHex} onChange={(e) => setInitLdevIdHex(e.target.value)} placeholder="Auto (least free)" /></td></tr>
                      <tr><th>Interval (0–255)</th><td><input className="sn-input w-24 font-mono" type="number" min={0} max={255} value={interval} onChange={(e) => setInterval(e.target.value)} /></td></tr>
                      <tr><th>CLPR (0–31)</th><td><input className="sn-input w-24 font-mono" type="number" min={0} max={31} value={clprId} onChange={(e) => setClprId(e.target.value)} /></td></tr>
                    </tbody>
                  </table>
                )}
              </div>
            ),
          },
          {
            label: "Confirm",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-40">Provisioning Type</th><td className="font-mono">{provType}</td></tr>
                  <tr><th>Backing Resource</th><td className="font-mono">{provType === "DP" ? `Pool ${poolIdInput}` : `Parity Group ${pgIdInput}`}</td></tr>
                  <tr><th>Capacity × Count</th><td className="font-mono font-semibold">{capValue} {capUnit} × {batchCount}</td></tr>
                  <tr><th>Name Pattern</th><td className="font-mono">{namePrefix}{initialNum}</td></tr>
                  <tr><th>Initial ID / Interval / CLPR</th><td className="font-mono">{initLdevIdHex || "Auto"} / {interval} / CLPR {clprId}</td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Expand V-VOL Wizard (SOP PDF pp.14-18) */}
      <WizardDialog
        open={Boolean(extendTarget)}
        title={`Expand V-VOL — ${extendTarget ? formatLdevSn(extendTarget.ldev_id) : ""}`}
        currentStep={extendStep}
        onStepChange={setExtendStep}
        onClose={() => setExtendTarget(null)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[500px]"
        finishLabel="Apply"
        onFinish={async () => {
          if (!extendTarget) return;
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; host_notice?: string; error?: string }>("/api/v1/trainee/ldevs/expand", {
              ldev_id: extendTarget.ldev_id,
              mode: extendMode,
              capacity_value: Number(extendVal),
              capacity_unit: extendUnit,
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Expansion failed." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: "Expand V-VOL", target: formatLdevSn(extendTarget.ldev_id), status: "Completed", message: `${extendMode}=${extendVal} ${extendUnit}` });
            pushToast("success", "V-VOL Expanded", res.host_notice || "Rescan host to detect new size.");
            await qc.invalidateQueries();
            setExtendTarget(null);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Expand V-VOL",
            canProceed: Number(extendVal) > 0,
            content: (
              <div className="space-y-2 text-[11px]">
                <table className="sn-summary-table">
                  <tbody>
                    <tr><th className="w-40">Current Capacity</th><td className="font-mono">{extendTarget ? formatBytes(extendTarget.capacity_bytes) : "—"}</td></tr>
                    <tr>
                      <th>Mode</th>
                      <td className="space-x-4">
                        <label className="inline-flex items-center gap-1"><input type="radio" checked={extendMode === "additional"} onChange={() => setExtendMode("additional")} /> Specify Additional Capacity</label>
                        <label className="inline-flex items-center gap-1"><input type="radio" checked={extendMode === "total"} onChange={() => setExtendMode("total")} /> Specify Total Capacity</label>
                      </td>
                    </tr>
                    <tr>
                      <th>Capacity (min 0.01 GB)</th>
                      <td className="flex items-center gap-1.5">
                        <input className="sn-input w-28 font-mono" type="number" step="0.01" min="0.01" value={extendVal} onChange={(e) => setExtendVal(e.target.value)} />
                        <select className="sn-select w-20" value={extendUnit} onChange={(e) => setExtendUnit(e.target.value as "GB" | "TB")}>
                          <option value="GB">GB</option>
                          <option value="TB">TB</option>
                        </select>
                      </td>
                    </tr>
                  </tbody>
                </table>
                <div className="text-[10px] text-[#594318] bg-[#fdf9ef] border border-[#c9b37e] px-2 py-1">
                  SOP PDF p.18: After expanding the V-VOL on the storage array, the server/host OS must rescan to recognize the increased capacity.
                </div>
              </div>
            ),
          },
          {
            label: "Confirm",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-40">LDEV</th><td className="font-mono font-semibold">{extendTarget ? `${formatLdevSn(extendTarget.ldev_id)} (${extendTarget.ldev_name})` : ""}</td></tr>
                  <tr><th>Operation</th><td>{extendMode === "additional" ? `Add +${extendVal} ${extendUnit}` : `Set Total ${extendVal} ${extendUnit}`}</td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* 4-Step Add LUN Paths Wizard (SOP PDF pp.21-25) */}
      <WizardDialog
        open={lunOpen}
        title="Add LUN Paths"
        currentStep={lunStep}
        onStepChange={setLunStep}
        onClose={() => setLunOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[720px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const payload = proposedMappings.map((pm) => ({
              port_id: pm.port_id,
              host_group_id: pm.hg_id,
              ldev_id: pm.ldev_id,
              lun_id: lunIdOverrides[pm.key]?.trim() ? Number(lunIdOverrides[pm.key]) : null,
            }));
            const res = await traineeApi.post<{ success: boolean; mappings?: unknown[]; error?: string }>(
              "/api/v1/trainee/hosts/map-lun-batch",
              { mappings: payload }
            );
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Add LUN Paths failed." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: "Add LUN Paths", target: `${payload.length} path(s)`, status: "Completed", message: "Mapped selected LDEVs to Host Groups." });
            pushToast("success", "LUN Paths Added", `${payload.length} path(s) created.`);
            await qc.invalidateQueries();
            setLunOpen(false);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Select LDEVs",
            canProceed: lunLdevIds.length > 0,
            content: (
              <div className="max-h-56 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                <table className="sn-table">
                  <thead><tr><th className="w-8"></th><th>LDEV ID</th><th>Name</th><th>Capacity</th><th>Paths</th></tr></thead>
                  <tbody>
                    {ldevs.map((l) => {
                      const checked = lunLdevIds.includes(l.ldev_id);
                      return (
                        <tr key={l.ldev_id} className={`cursor-pointer ${checked ? "sn-row-selected" : ""}`} onClick={() => setLunLdevIds((p) => checked ? p.filter((x) => x !== l.ldev_id) : [...p, l.ldev_id])}>
                          <td><input type="checkbox" checked={checked} readOnly /></td>
                          <td className="font-mono font-semibold">{formatLdevSn(l.ldev_id)}</td>
                          <td>{l.ldev_name}{l.is_external ? " [EXT]" : ""}</td>
                          <td className="font-mono">{formatBytes(l.capacity_bytes)}</td>
                          <td className="font-mono">{(hostPathsByLdev[l.ldev_id] ?? []).length}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ),
          },
          {
            label: "Select Host Groups",
            canProceed: lunHgKeys.length > 0,
            content: (
              <div className="max-h-56 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                <table className="sn-table">
                  <thead><tr><th className="w-8"></th><th>Port</th><th>Host Group</th><th>Host Mode</th><th>LUNs</th></tr></thead>
                  <tbody>
                    {(hosts.data ?? []).map((hg) => {
                      const k = `${hg.port_id}:${hg.host_group_id}`;
                      const checked = lunHgKeys.includes(k);
                      return (
                        <tr key={k} className={`cursor-pointer ${checked ? "sn-row-selected" : ""}`} onClick={() => setLunHgKeys((p) => checked ? p.filter((x) => x !== k) : [...p, k])}>
                          <td><input type="checkbox" checked={checked} readOnly /></td>
                          <td className="font-mono font-semibold">{hg.port_id}</td>
                          <td>{hg.host_group_name} ({hg.host_group_id})</td>
                          <td className="font-mono">{hg.host_mode}</td>
                          <td className="font-mono">{hg.lun_mappings.length}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ),
          },
          {
            label: "LUN IDs",
            content: (
              <div className="max-h-56 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                <table className="sn-table">
                  <thead><tr><th>LDEV</th><th>Port / Host Group</th><th>LUN ID (blank = Auto)</th></tr></thead>
                  <tbody>
                    {proposedMappings.map((pm) => (
                      <tr key={pm.key}>
                        <td className="font-mono">{formatLdevSn(pm.ldev_id)}</td>
                        <td className="font-mono">{pm.port_id}:{pm.hg_id} ({pm.hg_name})</td>
                        <td>
                          <input
                            className="sn-input w-24 font-mono"
                            placeholder="Auto"
                            value={lunIdOverrides[pm.key] ?? ""}
                            onChange={(e) => setLunIdOverrides((prev) => ({ ...prev, [pm.key]: e.target.value }))}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ),
          },
          {
            label: "Confirm",
            content: (
              <div className="text-[11px] space-y-2">
                <p>Click <strong>Apply</strong> to create <strong>{proposedMappings.length}</strong> LUN path(s).</p>
                <div className="max-h-40 overflow-y-auto sn-scrollbar font-mono text-[10px] border border-[#b9bec5] p-2 bg-[#f8f9fa]">
                  {proposedMappings.map((pm) => (
                    <div key={pm.key}>{formatLdevSn(pm.ldev_id)} → {pm.port_id}:{pm.hg_id} ({pm.hg_name}) LUN {lunIdOverrides[pm.key]?.trim() || "Auto"}</div>
                  ))}
                </div>
              </div>
            ),
          },
        ]}
      />

      {/* Delete LUN Paths Dialog (SOP PDF pp.26-28) */}
      <WizardDialog
        open={unmapOpen}
        title="Delete LUN Paths"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setUnmapOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[580px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const payload = deleteAllPaths
              ? { delete_all_for_ldev_ids: selectedRows.map((r) => r.ldev_id) }
              : {
                  paths: pathsForSelectedLdevs
                    .filter((p) => unmapSelectedKeys.includes(p.key))
                    .map((p) => ({ port_id: p.port_id, host_group_id: p.hg_id, lun_id: p.lun_id })),
                };
            const res = await traineeApi.post<{ success: boolean; removed?: unknown[]; error?: string }>(
              "/api/v1/trainee/hosts/unmap-lun-batch",
              payload
            );
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Delete LUN Paths failed." });
              return;
            }
            pushToast("success", "LUN Paths Removed", `Deleted ${res.removed?.length ?? 0} path(s).`);
            await qc.invalidateQueries();
            setUnmapOpen(false);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Confirm Paths",
            canProceed: deleteAllPaths || unmapSelectedKeys.length > 0,
            content: (
              <div className="space-y-2 text-[11px]">
                <label className="inline-flex items-center gap-2 font-semibold cursor-pointer">
                  <input type="checkbox" checked={deleteAllPaths} onChange={(e) => setDeleteAllPaths(e.target.checked)} />
                  Delete all defined LUN paths to selected LDEVs
                </label>
                {!deleteAllPaths && (
                  <div className="max-h-48 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                    <table className="sn-table">
                      <thead><tr><th className="w-8"></th><th>LDEV</th><th>Port / HG</th><th>LUN</th></tr></thead>
                      <tbody>
                        {pathsForSelectedLdevs.map((p) => {
                          const checked = unmapSelectedKeys.includes(p.key);
                          return (
                            <tr key={p.key} className="cursor-pointer" onClick={() => setUnmapSelectedKeys((prev) => checked ? prev.filter((x) => x !== p.key) : [...prev, p.key])}>
                              <td><input type="checkbox" checked={checked} readOnly /></td>
                              <td className="font-mono">{formatLdevSn(p.ldev_id)}</td>
                              <td className="font-mono">{p.port_id}:{p.hg_id} ({p.hg_name})</td>
                              <td className="font-mono">{p.lun_id}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            ),
          },
        ]}
      />

      {/* Delete LDEVs Confirm */}
      <ConfirmDialog
        open={deleteTargets.length > 0}
        title={`Delete LDEV(s) (${deleteTargets.length})`}
        description="Make sure Number of Paths is 0 for every selected LDEV (SOP PDF p.18). Backend enforces path, Pool-VOL, and replication checks."
        targetLabel={deleteTargets.map((l) => `${formatLdevSn(l.ldev_id)} (${l.ldev_name})`).join(", ")}
        confirmLabel="Apply Delete"
        submitting={submitting}
        error={dialogErr}
        onCancel={() => { setDeleteTargets([]); setDialogErr(null); }}
        onConfirm={async () => {
          setSubmitting(true);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/ldevs/delete", {
              ldev_ids: deleteTargets.map((l) => l.ldev_id),
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Cannot delete LDEV(s)." });
              return;
            }
            pushToast("success", "LDEVs Deleted", `Removed ${deleteTargets.length} LDEV(s).`);
            setSelectedIds([]);
            setInspectLdev(null);
            await qc.invalidateQueries();
            setDeleteTargets([]);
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
