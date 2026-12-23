import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  Plus,
  Search,
  Settings2,
  Trash2,
  Power,
  RefreshCw,
  ArrowUp,
  ArrowDown,
  Info,
  Cable,
  HardDrive,
  ArrowRightLeft,
} from "lucide-react";
import { useOverviewQuery, usePortsQuery, useUvmQuery } from "@/api/queries";
import { traineeApi } from "@/api/client";
import type {
  ExternalPath,
  ExternalPathGroup,
  ExternalStorageSystem,
  MappedExternalVolume,
} from "@/api/types";
import { formatBytes, formatBytesCompact, formatLdevSn, formatWwn, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";
import { WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

type UvmTab = "SYSTEMS" | "PATH_GROUPS" | "PATHS" | "MAPPED_VOLUMES";

export function ExternalStoragePage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, triggerAction, clearQuickAction, navigate } = useConsole();
  const overview = useOverviewQuery();
  const uvm = useUvmQuery();
  const ports = usePortsQuery();

  const [tab, setTab] = useState<UvmTab>("SYSTEMS");
  const [selectedSysIds, setSelectedSysIds] = useState<string[]>([]);
  const [selectedPathIds, setSelectedPathIds] = useState<string[]>([]);
  const [selectedPg, setSelectedPg] = useState<ExternalPathGroup | null>(null);
  const [selectedMapped, setSelectedMapped] = useState<MappedExternalVolume | null>(null);

  // Register External System
  const [regOpen, setRegOpen] = useState(false);
  const [regId, setRegId] = useState("EXT-ARR-03");
  const [regVendor, setRegVendor] = useState("HITACHI");
  const [regModel, setRegModel] = useState("VSP");
  const [regSerial, setRegSerial] = useState("70001");
  const [regPathMode, setRegPathMode] = useState<"Multi" | "Single" | "APLB">("Multi");
  const [regWwn1, setRegWwn1] = useState("50060E8020000001");
  const [regWwn2, setRegWwn2] = useState("50060E8020000002");
  const [regVolGb, setRegVolGb] = useState("100");

  // Discover Target Ports
  const [discOpen, setDiscOpen] = useState(false);
  const [discLocalPorts, setDiscLocalPorts] = useState<string[]>([]);
  const [discResults, setDiscResults] = useState<Array<{ local_port_id: string; external_system_id: string; external_display_name: string; external_wwn: string; speed_gbps: number }>>([]);

  // 3-Step Add External Volumes Wizard (rd703312.pdf D-14..D-22)
  const [mapOpen, setMapOpen] = useState(false);
  const [mapStep, setMapStep] = useState(0);
  const [mapMode, setMapMode] = useState<"NEW" | "EXISTING">("EXISTING");
  const [newPgSystem, setNewPgSystem] = useState("EXT-VSP-01");
  const [newPgName, setNewPgName] = useState("EPathGroup0");
  const [newPgPaths, setNewPgPaths] = useState<Array<{ local_port_id: string; external_wwn: string }>>([]);
  const [chosenPgId, setChosenPgId] = useState<number | null>(null);
  const [chosenExtVolId, setChosenExtVolId] = useState("");
  const [mapExg, setMapExg] = useState("1-1");
  const [mapCreateLdev, setMapCreateLdev] = useState(true);
  const [mapUseExtCfg, setMapUseExtCfg] = useState(true);
  const [mapEmul, setMapEmul] = useState("OPEN-V");
  const [mapClpr, setMapClpr] = useState("0");
  const [mapCacheMode, setMapCacheMode] = useState(false);
  const [mapInflow, setMapInflow] = useState(false);
  const [mapLbMode, setMapLbMode] = useState("Normal Round-robin");
  const [mapMpBlade, setMapMpBlade] = useState("Auto");
  const [mapLdevName, setMapLdevName] = useState("");

  // Edit Policies Modal (rd703312.pdf D-23)
  const [polOpen, setPolOpen] = useState(false);
  const [polCache, setPolCache] = useState(false);
  const [polInflow, setPolInflow] = useState(false);
  const [polClpr, setPolClpr] = useState("0");
  const [polLb, setPolLb] = useState("Normal Round-robin");
  const [polBlade, setPolBlade] = useState("Auto");
  const [polEmul, setPolEmul] = useState("OPEN-V");

  // Edit Mapped Volume Modal (rd703312.pdf D-25)
  const [editMv, setEditMv] = useState<MappedExternalVolume | null>(null);
  const [mvCache, setMvCache] = useState(false);
  const [mvInflow, setMvInflow] = useState(false);
  const [mvLb, setMvLb] = useState("Normal Round-robin");
  const [mvBlade, setMvBlade] = useState("Auto");

  // Edit External WWN Modal (rd703312.pdf p. 5-8)
  const [wwnTarget, setWwnTarget] = useState<ExternalPath | null>(null);
  const [wwnQDepth, setWwnQDepth] = useState("8");
  const [wwnTimeout, setWwnTimeout] = useState("15");
  const [wwnWatch, setWwnWatch] = useState("10");

  // Edit Path Group Paths / Priority Modal (rd703312.pdf D-28)
  const [editPgTarget, setEditPgTarget] = useState<ExternalPathGroup | null>(null);
  const [draftPaths, setDraftPaths] = useState<Array<{ local_port_id: string; external_wwn: string; priority: number; status?: string }>>([]);

  // Delete Mapped Volume 2-question Wizard (rd703312.pdf p. 5-23, D-33)
  const [delMv, setDelMv] = useState<MappedExternalVolume | null>(null);
  const [delDisconnectedAns, setDelDisconnectedAns] = useState<"yes" | "no">("yes");
  const [delForceNoDestageAns, setDelForceNoDestageAns] = useState<"yes" | "no">("no");

  // Disconnect / Reconnect External Paths Wizard (rd703312.pdf pp. 5-9..5-10, D-35..D-37)
  const [pathOpMode, setPathOpMode] = useState<"disconnect" | "reconnect" | null>(null);
  const [pathBy, setPathBy] = useState<"port" | "wwn">("port");
  const [pathTargetVal, setPathTargetVal] = useState("");

  // Delete External Paths Dialog (reusing Delete LUN Paths pattern from Logical Devices)
  const [delPathsOpen, setDelPathsOpen] = useState(false);
  const [deleteAllExtPaths, setDeleteAllExtPaths] = useState(false);
  const [delPathSelectedIds, setDelPathSelectedIds] = useState<string[]>([]);

  // View External LUN Properties dialog (rd703312.pdf p. 5-2, D-41..D-43)
  const [propsOpen, setPropsOpen] = useState(false);
  const [propsData, setPropsData] = useState<{
    ldev_hex: string | null;
    external_system: string;
    control_info_blocks: number;
    path_group: string;
    host_io_ready: boolean;
    mapping: MappedExternalVolume;
    external_paths: ExternalPath[];
    host_lu_paths: Array<{ port_id: string; host_group_id: number; host_group_name: string; lun_id: number }>;
  } | null>(null);

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  useEffect(() => {
    if (triggerAction === "uvm-map") {
      clearQuickAction();
      openMapWizard();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [triggerAction]);

  const openMapWizard = () => {
    const data = uvm.data;
    setErr(null);
    setMapStep(0);
    setMapMode((data?.path_groups.length ?? 0) > 0 ? "EXISTING" : "NEW");
    setChosenPgId(data?.path_groups[0]?.path_group_id ?? null);
    setNewPgSystem(data?.systems[0]?.system_id ?? "EXT-VSP-01");
    setNewPgName(`EPathGroup${data?.path_groups.length ?? 0}`);
    setNewPgPaths([]);
    setChosenExtVolId("");
    setMapExg("1-1");
    setMapCreateLdev(data?.default_policies.allow_simultaneous_ldev_creation ?? true);
    setMapUseExtCfg(data?.default_policies.use_external_system_config ?? true);
    setMapEmul(data?.default_policies.base_emulation_type ?? "OPEN-V");
    setMapClpr(String(data?.default_policies.clpr_id ?? 0));
    setMapCacheMode(data?.default_policies.cache_mode_enabled ?? false);
    setMapInflow(data?.default_policies.inflow_control_enabled ?? false);
    setMapLbMode(data?.default_policies.load_balance_mode ?? "Normal Round-robin");
    setMapMpBlade(data?.default_policies.mp_blade ?? "Auto");
    setMapLdevName("");
    setMapOpen(true);
  };

  if (uvm.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="External Storages (Universal Volume Manager)" breadcrumbs={["VSP 5600", "External Storages"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (uvm.isError || !uvm.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="External Storages (Universal Volume Manager)" breadcrumbs={["VSP 5600", "External Storages"]} onRefresh={() => void uvm.refetch()} />
        <StateMessage kind="error" onRetry={() => void uvm.refetch()} />
      </div>
    );
  }

  const d = uvm.data;
  const localExtPorts = d.local_external_ports;
  const selectedSys = selectedSysIds.length === 1 ? d.systems.find((s) => s.system_id === selectedSysIds[0]) ?? null : null;

  const activeMapSystemId =
    mapMode === "EXISTING"
      ? d.path_groups.find((pg) => pg.path_group_id === chosenPgId)?.external_system_id ?? ""
      : newPgSystem;
  const candidateVols = d.discovered_volumes.filter((v) => v.external_system_id === activeMapSystemId && !v.is_mapped);

  const sysCols: GridColumn<ExternalStorageSystem>[] = [
    { key: "display_name", header: "Vendor / Model / Serial Number", sortable: true, render: (r) => <span className="font-mono font-semibold text-[#1453a6]">{r.display_name}</span> },
    { key: "status", header: "Status", width: "105px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "path_mode", header: "Path Mode", width: "90px", render: (r) => <StatusPill status={r.path_mode} tone="info" /> },
    { key: "path_group_count", header: "Path Groups", width: "96px", align: "right", render: (r) => <span className="font-mono">{r.path_group_count}</span> },
    { key: "mapped_volume_count", header: "Mapped Vols", width: "96px", align: "right", render: (r) => <span className="font-mono">{r.mapped_volume_count}</span> },
    { key: "ports", header: "Target Port WWNs", render: (r) => <span className="font-mono text-[10px]">{r.target_ports.map((p) => formatWwn(p.wwn)).join(", ")}</span> },
  ];

  const pathCols: GridColumn<ExternalPath>[] = [
    { key: "path_group_name", header: "Path Group", width: "120px", render: (r) => <span className="font-mono">{r.path_group_name}</span> },
    { key: "priority", header: "Priority", width: "68px", align: "center", render: (r) => <span className="font-mono font-semibold">#{r.priority}</span> },
    { key: "local_port_id", header: "Local Port", width: "86px", render: (r) => <span className="font-mono font-semibold">{r.local_port_id}</span> },
    { key: "external_wwn", header: "External WWN", render: (r) => <span className="font-mono">{formatWwn(r.external_wwn)}</span> },
    { key: "external_display_name", header: "External System", render: (r) => <span className="text-[10.5px]">{r.external_display_name}</span> },
    { key: "status", header: "Status", width: "100px", render: (r) => <StatusOrb status={r.status} /> },
    { key: "q_depth", header: "QDepth", width: "66px", align: "right", render: (r) => <span className="font-mono">{r.q_depth}</span> },
    { key: "io_timeout_sec", header: "I/O TO (s)", width: "76px", align: "right", render: (r) => <span className="font-mono">{r.io_timeout_sec}</span> },
    { key: "path_blockade_watch_sec", header: "Watch (s)", width: "74px", align: "right", render: (r) => <span className="font-mono">{r.path_blockade_watch_sec}</span> },
    {
      key: "actions",
      header: "Actions",
      width: "215px",
      render: (r) => (
        <div className="flex items-center gap-1">
          <button
            type="button"
            className="sn-btn-light h-[19px] text-[10px]"
            onClick={() => {
              setErr(null);
              setWwnTarget(r);
              setWwnQDepth(String(r.q_depth));
              setWwnTimeout(String(r.io_timeout_sec));
              setWwnWatch(String(r.path_blockade_watch_sec));
            }}
          >
            Edit WWN
          </button>
          <button
            type="button"
            className="sn-btn-light h-[19px] text-[10px]"
            onClick={async () => {
              const endpoint = r.status === "Disconnect" ? "/api/v1/trainee/uvm/paths/reconnect" : "/api/v1/trainee/uvm/paths/disconnect";
              const res = await traineeApi.post<{ success: boolean; error?: string }>(endpoint, { mode: "port", value: r.local_port_id });
              if (!res.success) pushToast("error", "Path Action Failed", res.error || "Rejected");
              else {
                pushToast("success", r.status === "Disconnect" ? "Path Reconnected" : "Path Disconnected", r.local_port_id);
                await qc.invalidateQueries();
              }
            }}
          >
            <Power className="size-2.5" /> {r.status === "Disconnect" ? "Reconnect" : "Disconnect"}
          </button>
        </div>
      ),
    },
  ];

  const mappedCols: GridColumn<MappedExternalVolume>[] = [
    { key: "ldev_hex", header: "Local LDEV", width: "84px", render: (r) => <span className="font-mono font-semibold text-[#1453a6]">{r.ldev_id !== null ? formatLdevSn(r.ldev_id) : "None"}</span> },
    { key: "exg_id", header: "ExG", width: "60px", render: (r) => <span className="font-mono">{r.exg_id}</span> },
    { key: "external_system_id", header: "External System", width: "105px", render: (r) => <span className="font-mono text-[10px]">{r.external_system_id}</span> },
    { key: "status", header: "Status", width: "92px", render: (r) => <StatusOrb status={r.status} /> },
    { key: "capacity_bytes", header: "Capacity", width: "86px", align: "right", render: (r) => <span className="font-mono">{formatBytesCompact(r.capacity_bytes)}</span> },
    { key: "emulation_type", header: "Emulation", width: "78px", render: (r) => <span className="font-mono">{r.emulation_type}</span> },
    { key: "cache_mode_enabled", header: "Cache Mode", width: "100px", render: (r) => <span className="font-mono text-[10px]">{r.cache_mode_enabled ? "Enable (Async)" : "Disable (Sync)"}</span> },
    { key: "inflow_control_enabled", header: "Inflow", width: "64px", render: (r) => <span className="font-mono text-[10px]">{r.inflow_control_enabled ? "Enable" : "Disable"}</span> },
    { key: "load_balance_mode", header: "LB Mode", width: "120px", render: (r) => <span className="text-[10px]">{r.load_balance_mode}</span> },
    { key: "mp_blade", header: "MP Blade", width: "72px", render: (r) => <span className="font-mono">{r.mp_blade}</span> },
    { key: "host_lu_path_count", header: "LU Paths", width: "70px", align: "center", render: (r) => <StatusPill status={r.host_io_ready ? `${r.host_lu_path_count} READY` : `${r.host_lu_path_count} NO I/O`} tone={r.host_io_ready ? "normal" : "warning"} /> },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="External Storages (Universal Volume Manager)"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "External Storages"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void uvm.refetch()}
        refreshing={uvm.isFetching}
      />

      {/* Appendix D Summary Panel (rd703312.pdf p. D-3) */}
      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-48">External Storage Systems</th>
              <td className="font-mono w-16">{d.summary.external_system_count}</td>
              <th className="w-44">External Volumes Mapped</th>
              <td className="font-mono w-16">{d.summary.external_volume_count}</td>
              <th className="w-40">Local External Ports</th>
              <td className={`font-mono w-16 ${d.summary.local_external_port_count === 0 ? "text-[#b45309] font-semibold" : "text-[#2d6e35] font-semibold"}`}>
                {d.summary.local_external_port_count}
              </td>
            </tr>
            <tr>
              <th>External Paths</th>
              <td className="font-mono">{d.summary.external_path_count}</td>
              <th>External Volume Capacity</th>
              <td className="font-mono">{formatBytesCompact(d.summary.external_volume_capacity_bytes)}</td>
              <th>Path Groups</th>
              <td className="font-mono">{d.summary.external_path_group_count}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      {/* Prerequisite / Simulation Notice */}
      <div className="mx-2 mt-1.5 flex items-start justify-between gap-2 border border-[#c9b37e] bg-[#fdf9ef] px-2.5 py-1.5 text-[10.5px] text-[#594318]">
        <div className="flex items-start gap-2">
          <Info className="size-3.5 shrink-0 mt-0.5" />
          <span>{d.simulation_notice}</span>
        </div>
        {localExtPorts.length === 0 && (
          <button
            type="button"
            className="sn-btn-light h-[20px] text-[10px] shrink-0"
            onClick={() => navigate("san", { subTab: "PORTS" })}
          >
            <Cable className="size-3" /> Set Port to External
          </button>
        )}
      </div>

      <FolderTabs
        activeId={tab}
        onChange={(id) => setTab(id as UvmTab)}
        tabs={[
          { id: "SYSTEMS", label: "External Storage Systems", count: d.systems.length },
          { id: "PATH_GROUPS", label: "External Path Groups", count: d.path_groups.length },
          { id: "PATHS", label: "External Paths", count: d.paths.length },
          { id: "MAPPED_VOLUMES", label: "Mapped Volumes", count: d.mapped_volumes.length },
        ]}
      />

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2 overflow-hidden">
        {tab === "SYSTEMS" && (
          <DataGrid
            data={d.systems}
            columns={sysCols}
            getRowId={(r) => r.system_id}
            selectable
            selectedIds={selectedSysIds}
            onSelectionChange={setSelectedSysIds}
            filterText={(r) => `${r.display_name} ${r.status} ${r.path_mode}`}
            toolbar={
              <>
                <button type="button" className="sn-btn sn-btn-primary" onClick={openMapWizard}>
                  <Plus className="size-3" /> Add External Volumes
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  onClick={() => {
                    setErr(null);
                    setDiscLocalPorts(localExtPorts.map((p) => p.port_id));
                    setDiscResults([]);
                    setDiscOpen(true);
                  }}
                >
                  <Search className="size-3" /> Discover External Ports
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  onClick={() => { setErr(null); setRegOpen(true); }}
                >
                  <HardDrive className="size-3" /> Register System
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  onClick={() => {
                    setErr(null);
                    setPolCache(d.default_policies.cache_mode_enabled);
                    setPolInflow(d.default_policies.inflow_control_enabled);
                    setPolClpr(String(d.default_policies.clpr_id));
                    setPolLb(d.default_policies.load_balance_mode);
                    setPolBlade(d.default_policies.mp_blade);
                    setPolEmul(d.default_policies.base_emulation_type);
                    setPolOpen(true);
                  }}
                >
                  <Settings2 className="size-3" /> Edit Policies
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selectedSys || busy}
                  onClick={async () => {
                    if (!selectedSys) return;
                    const res = await traineeApi.post<{ success: boolean; error?: string }>(`/api/v1/trainee/uvm/systems/${selectedSys.system_id}/disconnect`, {});
                    if (!res.success) pushToast("error", "Disconnect Failed", res.error || "Rejected");
                    else { pushToast("success", "External System Disconnected", selectedSys.display_name); await qc.invalidateQueries(); }
                  }}
                >
                  <Power className="size-3" /> Disconnect System
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selectedSys || busy}
                  onClick={async () => {
                    if (!selectedSys) return;
                    const res = await traineeApi.post<{ success: boolean; error?: string }>(`/api/v1/trainee/uvm/systems/${selectedSys.system_id}/reconnect`, {});
                    if (!res.success) pushToast("error", "Reconnect Failed", res.error || "Rejected");
                    else { pushToast("success", "External System Reconnected", selectedSys.display_name); await qc.invalidateQueries(); }
                  }}
                >
                  <RefreshCw className="size-3" /> Reconnect System
                </button>
              </>
            }
          />
        )}

        {tab === "PATH_GROUPS" && (
          <div className="flex-1 min-h-0 flex flex-col gap-2">
            <DataGrid
              data={d.path_groups}
              getRowId={(r) => String(r.path_group_id)}
              onRowClick={(r) => setSelectedPg(r)}
              activeRowId={selectedPg ? String(selectedPg.path_group_id) : null}
              columns={[
                { key: "path_group_id", header: "PG ID", width: "70px", render: (r) => <span className="font-mono font-semibold">{r.path_group_id}</span> },
                { key: "name", header: "Name", render: (r) => <span className="font-mono">{r.name}</span> },
                { key: "external_system_id", header: "External System", render: (r) => <span className="font-mono">{r.external_system_id}</span> },
                { key: "status", header: "Status", width: "100px", render: (r) => <StatusOrb status={r.status} /> },
                { key: "path_count", header: "Paths", width: "70px", align: "right", render: (r) => <span className="font-mono">{r.path_count}</span> },
                { key: "top_path", header: "Top Priority Path", render: (r) => <span className="font-mono text-[10px]">{r.top_path || "—"}</span> },
              ]}
              toolbar={
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selectedPg}
                  onClick={() => {
                    if (!selectedPg) return;
                    setErr(null);
                    setEditPgTarget(selectedPg);
                    setDraftPaths(selectedPg.paths.map((p) => ({ ...p })));
                  }}
                >
                  <Settings2 className="size-3" /> Edit External Path Configuration
                </button>
              }
            />
          </div>
        )}

        {tab === "PATHS" && (
          <DataGrid
            data={d.paths}
            columns={pathCols}
            getRowId={(r) => r.path_id}
            selectable
            selectedIds={selectedPathIds}
            onSelectionChange={setSelectedPathIds}
            filterText={(r) => `${r.local_port_id} ${r.external_wwn} ${r.path_group_name ?? ""} ${r.status}`}
            toolbar={
              <>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={d.paths.length === 0}
                  onClick={() => {
                    setErr(null);
                    setPathOpMode("disconnect");
                    setPathBy("port");
                    setPathTargetVal(d.paths[0]?.local_port_id ?? "");
                  }}
                >
                  <Power className="size-3" /> Disconnect External Paths
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={d.paths.length === 0}
                  onClick={() => {
                    setErr(null);
                    setPathOpMode("reconnect");
                    setPathBy("port");
                    setPathTargetVal(d.paths[0]?.local_port_id ?? "");
                  }}
                >
                  <RefreshCw className="size-3" /> Reconnect External Paths
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-danger"
                  disabled={d.paths.length === 0}
                  onClick={() => {
                    setErr(null);
                    setDeleteAllExtPaths(false);
                    setDelPathSelectedIds(
                      selectedPathIds.length > 0 ? [...selectedPathIds] : d.paths.map((p) => p.path_id)
                    );
                    setDelPathsOpen(true);
                  }}
                >
                  <Trash2 className="size-3" /> Delete Paths
                </button>
              </>
            }
          />
        )}

        {tab === "MAPPED_VOLUMES" && (
          <>
            <DataGrid
              data={d.mapped_volumes}
              columns={mappedCols}
              getRowId={(r) => r.mapping_id}
              onRowClick={(r) => setSelectedMapped(r)}
              activeRowId={selectedMapped?.mapping_id ?? null}
              filterText={(r) => `${r.mapping_id} ${r.exg_id} ${r.ldev_hex ?? ""} ${r.status}`}
              toolbar={
                <>
                  <button type="button" className="sn-btn sn-btn-primary" onClick={openMapWizard}>
                    <Plus className="size-3" /> Add External Volumes
                  </button>
                  <button
                    type="button"
                    className="sn-btn"
                    onClick={() => navigate("volume-migration")}
                  >
                    <ArrowRightLeft className="size-3" /> Volume Migration
                  </button>
                  <button
                    type="button"
                    className="sn-btn"
                    disabled={!selectedMapped}
                    onClick={() => {
                      if (!selectedMapped) return;
                      setErr(null);
                      setEditMv(selectedMapped);
                      setMvCache(selectedMapped.cache_mode_enabled);
                      setMvInflow(selectedMapped.inflow_control_enabled);
                      setMvLb(selectedMapped.load_balance_mode);
                      setMvBlade(selectedMapped.mp_blade);
                    }}
                  >
                    <Settings2 className="size-3" /> Edit / Assign MP Blade
                  </button>
                  <button
                    type="button"
                    className="sn-btn"
                    disabled={!selectedMapped}
                    onClick={async () => {
                      if (!selectedMapped) return;
                      const isDisc = selectedMapped.status === "Disconnect";
                      const url = `/api/v1/trainee/uvm/volumes/${encodeURIComponent(selectedMapped.mapping_id)}/${isDisc ? "reconnect" : "disconnect"}`;
                      const res = await traineeApi.post<{ success: boolean; transition?: string; error?: string }>(url, {});
                      if (!res.success) pushToast("error", "Operation Failed", res.error || "Rejected");
                      else {
                        pushToast("success", isDisc ? "Volume Reconnected" : "Volume Disconnected", res.transition || selectedMapped.mapping_id);
                        await qc.invalidateQueries();
                        setSelectedMapped(null);
                      }
                    }}
                  >
                    <Power className="size-3" /> {selectedMapped?.status === "Disconnect" ? "Reconnect Volume" : "Disconnect Volume"}
                  </button>
                  <button
                    type="button"
                    className="sn-btn"
                    disabled={!selectedMapped}
                    onClick={async () => {
                      if (!selectedMapped) return;
                      setErr(null);
                      try {
                        const res = await traineeApi.get<{ success: boolean; error?: string } & NonNullable<typeof propsData>>(
                          `/api/v1/trainee/uvm/volumes/${encodeURIComponent(selectedMapped.mapping_id)}/properties`
                        );
                        if (!res.success) {
                          pushToast("error", "Properties Failed", res.error || "Unable to load properties");
                          return;
                        }
                        setPropsData(res);
                        setPropsOpen(true);
                      } catch (e) {
                        pushToast("error", "Properties Failed", toBackendErrorInfo(e).message);
                      }
                    }}
                  >
                    <Info className="size-3" /> View External LUN Properties
                  </button>
                  <button
                    type="button"
                    className="sn-btn sn-btn-danger"
                    disabled={!selectedMapped}
                    onClick={() => {
                      if (selectedMapped) {
                        setErr(null);
                        setDelDisconnectedAns(selectedMapped.status === "Disconnect" ? "yes" : "no");
                        setDelForceNoDestageAns("no");
                        setDelMv(selectedMapped);
                      }
                    }}
                  >
                    <Trash2 className="size-3" /> Delete Mapping
                  </button>
                </>
              }
            />
            {selectedMapped && (
              <div className="shrink-0 border border-[#b9bec5] bg-white p-2.5 text-[11px] flex flex-wrap gap-x-6 gap-y-1">
                <div><strong>Write Mode:</strong> {selectedMapped.write_mode_summary}</div>
                <div><strong>Path Mode:</strong> <span className="font-mono">{selectedMapped.path_mode}</span></div>
                <div><strong>CLPR:</strong> <span className="font-mono">CLPR{selectedMapped.clpr_id}</span></div>
                <div><strong>Blocks:</strong> <span className="font-mono">{selectedMapped.capacity_blocks.toLocaleString()}</span></div>
                {!selectedMapped.host_io_ready && (
                  <button type="button" className="sn-link" onClick={() => navigate("ldevs")}>
                    → Assign Host LU Path on Logical Devices before host I/O (rd703312.pdf p. 4-11)
                  </button>
                )}
              </div>
            )}
          </>
        )}
      </div>

      {/* 3-Step Add External Volumes Wizard */}
      <WizardDialog
        open={mapOpen}
        title="Add External Volumes"
        currentStep={mapStep}
        onStepChange={setMapStep}
        onClose={() => setMapOpen(false)}
        submitting={busy}
        error={err}
        widthClass="max-w-[700px]"
        finishLabel="Apply"
        onFinish={async () => {
          setBusy(true);
          setErr(null);
          try {
            let pgIdToUse = chosenPgId;
            if (mapMode === "NEW") {
              const pgRes = await traineeApi.post<{ success: boolean; path_group?: ExternalPathGroup; error?: string }>("/api/v1/trainee/uvm/path-groups", {
                external_system_id: newPgSystem,
                name: newPgName,
                paths: newPgPaths.map((p, i) => ({ ...p, priority: i + 1 })),
              });
              if (!pgRes.success || !pgRes.path_group) {
                setErr({ status: 400, message: pgRes.error || "Failed to create External Path Group." });
                return;
              }
              pgIdToUse = pgRes.path_group.path_group_id;
            }
            const mapRes = await traineeApi.post<{ success: boolean; mapped_volume?: MappedExternalVolume; error?: string }>("/api/v1/trainee/uvm/volumes/map", {
              path_group_id: pgIdToUse,
              ext_vol_id: chosenExtVolId,
              exg_id: mapExg,
              allow_simultaneous_ldev_creation: mapCreateLdev,
              use_external_system_config: mapUseExtCfg,
              base_emulation_type: mapEmul,
              clpr_id: Number(mapClpr),
              cache_mode_enabled: mapCacheMode,
              inflow_control_enabled: mapInflow,
              load_balance_mode: mapLbMode,
              mp_blade: mapMpBlade,
              ldev_name: mapLdevName,
            });
            if (!mapRes.success) {
              setErr({ status: 400, message: mapRes.error || "External volume mapping failed." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: "Map External Volume", target: chosenExtVolId, status: "Completed", message: `Mapped to LDEV ${mapRes.mapped_volume?.ldev_id ?? "none"}` });
            pushToast("success", "External Volume Mapped", `LDEV ${mapRes.mapped_volume?.ldev_id ?? "N/A"} created. Assign LU path for host I/O.`);
            await qc.invalidateQueries();
            setMapOpen(false);
            setTab("MAPPED_VOLUMES");
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setBusy(false);
          }
        }}
        steps={[
          {
            label: "Path Group",
            canProceed: mapMode === "EXISTING" ? chosenPgId !== null : newPgPaths.length > 0,
            content: (
              <div className="space-y-2.5 text-[11px]">
                <div className="space-x-4">
                  <label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="radio" checked={mapMode === "NEW"} onChange={() => setMapMode("NEW")} /> By New External Path Group</label>
                  <label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="radio" checked={mapMode === "EXISTING"} onChange={() => setMapMode("EXISTING")} /> By Existing External Path Group</label>
                </div>

                {mapMode === "NEW" ? (
                  <div className="space-y-2 border border-[#b9bec5] bg-white p-2">
                    {localExtPorts.length === 0 ? (
                      <div className="text-[#9c1b1b] bg-[#fdf1f1] border border-[#dfadad] p-2">
                        Prerequisite Missing (UVM Guide p. 4-2): No local VSP port is configured with Attribute = <strong>External</strong>. Go to Ports / Host Groups → Ports → Edit Ports and set an unused port to External.
                      </div>
                    ) : (
                      <>
                        <table className="sn-summary-table">
                          <tbody>
                            <tr>
                              <th className="w-36">Path Group Name</th>
                              <td><input className="sn-input w-48 font-mono" value={newPgName} onChange={(e) => setNewPgName(e.target.value)} /></td>
                            </tr>
                            <tr>
                              <th>External System</th>
                              <td>
                                <select className="sn-select w-64" value={newPgSystem} onChange={(e) => { setNewPgSystem(e.target.value); setNewPgPaths([]); }}>
                                  {d.systems.map((s) => <option key={s.system_id} value={s.system_id}>{s.display_name} ({s.path_mode})</option>)}
                                </select>
                              </td>
                            </tr>
                          </tbody>
                        </table>
                        <div className="font-semibold text-[10.5px]">Select Path(s) (Local External Port → External Target WWN)</div>
                        <div className="space-y-1 max-h-32 overflow-y-auto sn-scrollbar">
                          {localExtPorts.map((lp) =>
                            (d.systems.find((s) => s.system_id === newPgSystem)?.target_ports ?? []).map((tp) => {
                              const exists = newPgPaths.some((x) => x.local_port_id === lp.port_id && x.external_wwn === tp.wwn);
                              return (
                                <label key={`${lp.port_id}:${tp.wwn}`} className="flex items-center gap-2 font-mono text-[10px] cursor-pointer">
                                  <input
                                    type="checkbox"
                                    checked={exists}
                                    onChange={(e) =>
                                      setNewPgPaths((prev) =>
                                        e.target.checked ? [...prev, { local_port_id: lp.port_id, external_wwn: tp.wwn }] : prev.filter((x) => !(x.local_port_id === lp.port_id && x.external_wwn === tp.wwn))
                                      )
                                    }
                                  />
                                  <span>{lp.port_id} → {formatWwn(tp.wwn)} ({tp.port_id})</span>
                                </label>
                              );
                            })
                          )}
                        </div>
                      </>
                    )}
                  </div>
                ) : (
                  <div className="max-h-40 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                    <table className="sn-table">
                      <thead><tr><th className="w-8"></th><th>PG ID</th><th>Name</th><th>System</th><th>Paths</th></tr></thead>
                      <tbody>
                        {d.path_groups.length === 0 ? (
                          <tr><td colSpan={5} className="text-center py-4 text-[#8d949e]">No existing path groups. Switch to "By New External Path Group".</td></tr>
                        ) : (
                          d.path_groups.map((pg) => (
                            <tr key={pg.path_group_id} className={`cursor-pointer ${chosenPgId === pg.path_group_id ? "sn-row-selected" : ""}`} onClick={() => setChosenPgId(pg.path_group_id)}>
                              <td><input type="radio" checked={chosenPgId === pg.path_group_id} readOnly /></td>
                              <td className="font-mono font-semibold">{pg.path_group_id}</td>
                              <td className="font-mono">{pg.name}</td>
                              <td className="font-mono">{pg.external_system_id}</td>
                              <td className="font-mono">{pg.path_count}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            ),
          },
          {
            label: "External Volume & Policies",
            canProceed: Boolean(chosenExtVolId),
            content: (
              <div className="space-y-2 text-[11px]">
                <div className="font-semibold">Discovered External Volumes on {activeMapSystemId}</div>
                <div className="max-h-28 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                  <table className="sn-table">
                    <thead><tr><th className="w-8"></th><th>ID</th><th>Name</th><th>Capacity</th><th>Notes</th></tr></thead>
                    <tbody>
                      {candidateVols.length === 0 ? (
                        <tr><td colSpan={5} className="text-center py-3 text-[#8d949e]">No unmapped external volumes available.</td></tr>
                      ) : (
                        candidateVols.map((v) => (
                          <tr key={v.ext_vol_id} className={`cursor-pointer ${chosenExtVolId === v.ext_vol_id ? "sn-row-selected" : ""}`} onClick={() => { setChosenExtVolId(v.ext_vol_id); if (v.is_command_device) setMapCacheMode(false); }}>
                            <td><input type="radio" checked={chosenExtVolId === v.ext_vol_id} readOnly /></td>
                            <td className="font-mono">{v.ext_vol_id}</td>
                            <td className="font-mono">{v.name}</td>
                            <td className="font-mono">{formatBytesCompact(v.capacity_bytes)}</td>
                            <td>{v.is_management_lu ? <StatusPill status="MGMT LU (Blocked)" tone="critical" /> : v.is_command_device ? <StatusPill status="CMD DEV" tone="info" /> : "Ready"}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th className="w-40">ExG ID</th><td><input className="sn-input w-24 font-mono" value={mapExg} onChange={(e) => setMapExg(e.target.value)} /></td>
                      <th className="w-36">Local LDEV Name</th><td><input className="sn-input w-40 font-mono" value={mapLdevName} onChange={(e) => setMapLdevName(e.target.value)} placeholder="Auto" /></td>
                    </tr>
                    <tr>
                      <th>Simultaneous LDEV</th><td><label className="inline-flex items-center gap-1"><input type="checkbox" checked={mapCreateLdev} onChange={(e) => setMapCreateLdev(e.target.checked)} /> Yes</label></td>
                      <th>Use Ext System Config</th><td><label className="inline-flex items-center gap-1"><input type="checkbox" checked={mapUseExtCfg} onChange={(e) => setMapUseExtCfg(e.target.checked)} /> Yes (OPEN-V)</label></td>
                    </tr>
                    <tr>
                      <th>Base Emulation</th>
                      <td>
                        <select className="sn-select w-32 font-mono" disabled={mapCreateLdev && mapUseExtCfg} value={mapCreateLdev && mapUseExtCfg ? "OPEN-V" : mapEmul} onChange={(e) => setMapEmul(e.target.value)}>
                          {d.allowed_emulations.map((em) => <option key={em} value={em}>{em}</option>)}
                        </select>
                      </td>
                      <th>CLPR (0–31)</th><td><input className="sn-input w-20 font-mono" type="number" min={0} max={31} value={mapClpr} onChange={(e) => setMapClpr(e.target.value)} /></td>
                    </tr>
                    <tr>
                      <th>Cache Mode</th>
                      <td>
                        <select className="sn-select w-40" value={mapCacheMode ? "ON" : "OFF"} onChange={(e) => setMapCacheMode(e.target.value === "ON")}>
                          <option value="OFF">Disable (Sync — Safest)</option>
                          <option value="ON">Enable (Async — Sim)</option>
                        </select>
                      </td>
                      <th>Inflow Control</th>
                      <td>
                        <select className="sn-select w-32" value={mapInflow ? "ON" : "OFF"} onChange={(e) => setMapInflow(e.target.value === "ON")}>
                          <option value="OFF">Disable</option>
                          <option value="ON">Enable</option>
                        </select>
                      </td>
                    </tr>
                    <tr>
                      <th>Load Balance Mode</th>
                      <td>
                        <select className="sn-select w-44" value={mapLbMode} onChange={(e) => setMapLbMode(e.target.value)}>
                          <option value="Normal Round-robin">Normal Round-robin</option>
                          <option value="Extended Round-robin">Extended Round-robin</option>
                          <option value="Disable">Disable</option>
                        </select>
                      </td>
                      <th>MP Blade</th>
                      <td>
                        <select className="sn-select w-28 font-mono" value={mapMpBlade} onChange={(e) => setMapMpBlade(e.target.value)}>
                          {d.allowed_mp_blades.map((b) => <option key={b} value={b}>{b}</option>)}
                        </select>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            ),
          },
          {
            label: "Confirm",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-40">Path Group</th><td className="font-mono">{mapMode === "NEW" ? `NEW (${newPgName})` : `Existing PG ${chosenPgId}`}</td></tr>
                  <tr><th>External Volume</th><td className="font-mono font-semibold">{chosenExtVolId}</td></tr>
                  <tr><th>ExG / Emulation / CLPR</th><td className="font-mono">{mapExg} / {mapCreateLdev && mapUseExtCfg ? "OPEN-V" : mapEmul} / CLPR{mapClpr}</td></tr>
                  <tr><th>Cache Mode / Inflow</th><td className="font-mono">{mapCacheMode ? "Enable (Async)" : "Disable (Sync)"} / {mapInflow ? "Enable" : "Disable"}</td></tr>
                  <tr><th>LB Mode / MP Blade</th><td className="font-mono">{mapLbMode} / {mapMpBlade}</td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Register External System */}
      <WizardDialog
        open={regOpen}
        title="Register External Storage System"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setRegOpen(false)}
        submitting={busy}
        error={err}
        widthClass="max-w-[500px]"
        finishLabel="Register"
        onFinish={async () => {
          setBusy(true);
          setErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/uvm/systems", {
              system_id: regId.trim(),
              vendor: regVendor,
              model: regModel,
              serial_number: regSerial.trim(),
              path_mode: regPathMode,
              target_wwn_1: regWwn1,
              target_wwn_2: regWwn2,
              sample_volume_gb: Number(regVolGb),
            });
            if (!res.success) { setErr({ status: 400, message: res.error || "Registration failed." }); return; }
            pushToast("success", "External System Registered", `${regVendor} / ${regModel} / ${regSerial}`);
            await qc.invalidateQueries();
            setRegOpen(false);
          } catch (e) { setErr(toBackendErrorInfo(e)); } finally { setBusy(false); }
        }}
        steps={[{
          label: "System Details",
          content: (
            <table className="sn-summary-table text-[11px]">
              <tbody>
                <tr><th className="w-36">System ID</th><td><input className="sn-input w-48 font-mono" value={regId} onChange={(e) => setRegId(e.target.value)} /></td></tr>
                <tr><th>Vendor / Model</th><td className="flex gap-1.5"><input className="sn-input w-24" value={regVendor} onChange={(e) => setRegVendor(e.target.value)} /><input className="sn-input w-24" value={regModel} onChange={(e) => setRegModel(e.target.value)} /></td></tr>
                <tr><th>Serial Number</th><td><input className="sn-input w-36 font-mono" value={regSerial} onChange={(e) => setRegSerial(e.target.value)} /></td></tr>
                <tr><th>Path Mode</th><td><select className="sn-select w-36" value={regPathMode} onChange={(e) => setRegPathMode(e.target.value as "Multi" | "Single" | "APLB")}><option value="Multi">Multi</option><option value="Single">Single</option><option value="APLB">APLB</option></select></td></tr>
                <tr><th>Target WWN 1 / 2</th><td className="space-y-1"><input className="sn-input w-52 font-mono" value={regWwn1} onChange={(e) => setRegWwn1(e.target.value)} /><input className="sn-input w-52 font-mono" value={regWwn2} onChange={(e) => setRegWwn2(e.target.value)} /></td></tr>
                <tr><th>Sample Vol (GB)</th><td><input className="sn-input w-24 font-mono" type="number" value={regVolGb} onChange={(e) => setRegVolGb(e.target.value)} /></td></tr>
              </tbody>
            </table>
          ),
        }]}
      />

      {/* Discover External Target Ports */}
      <WizardDialog
        open={discOpen}
        title="Discover External Target Ports"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setDiscOpen(false)}
        submitting={busy}
        error={err}
        widthClass="max-w-[600px]"
        finishLabel="Scan External Ports"
        onFinish={async () => {
          setBusy(true);
          setErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; discovered?: typeof discResults; error?: string }>("/api/v1/trainee/uvm/discover-ports", { local_port_ids: discLocalPorts });
            if (!res.success) { setErr({ status: 400, message: res.error || "Discovery failed." }); return; }
            setDiscResults(res.discovered ?? []);
            pushToast("success", "Discovery Complete", `Found ${res.discovered?.length ?? 0} target path candidate(s).`);
            await qc.invalidateQueries();
          } catch (e) { setErr(toBackendErrorInfo(e)); } finally { setBusy(false); }
        }}
        steps={[{
          label: "Select Local External Ports",
          content: (
            <div className="space-y-2 text-[11px]">
              <div className="font-semibold">Select local ports with Attribute = External (UVM Guide p. D-38)</div>
              <div className="flex flex-wrap gap-2">
                {(ports.data ?? []).map((p) => {
                  const isExt = p.port_attribute === "External";
                  const checked = discLocalPorts.includes(p.port_id);
                  return (
                    <label key={p.port_id} className={`inline-flex items-center gap-1.5 border px-2 py-1 font-mono text-[10px] ${isExt ? "cursor-pointer bg-white border-[#86ca50]" : "opacity-50 bg-[#f0f1f3] border-[#c5c9cf]"}`}>
                      <input type="checkbox" disabled={!isExt} checked={checked} onChange={(e) => setDiscLocalPorts((prev) => e.target.checked ? [...prev, p.port_id] : prev.filter((x) => x !== p.port_id))} />
                      {p.port_id} ({p.port_attribute ?? "Target"})
                    </label>
                  );
                })}
              </div>
              {discResults.length > 0 && (
                <div className="max-h-36 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                  <table className="sn-table">
                    <thead><tr><th>Local Port</th><th>External System</th><th>External WWN</th><th>Speed</th></tr></thead>
                    <tbody>
                      {discResults.map((r, i) => (
                        <tr key={i}><td className="font-mono">{r.local_port_id}</td><td>{r.external_display_name}</td><td className="font-mono">{formatWwn(r.external_wwn)}</td><td className="font-mono">{r.speed_gbps}G</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ),
        }]}
      />

      {/* Edit Policies */}
      <WizardDialog
        open={polOpen}
        title="Edit Policies (UVM Default Mapping Settings)"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setPolOpen(false)}
        submitting={busy}
        error={err}
        widthClass="max-w-[460px]"
        finishLabel="Apply"
        onFinish={async () => {
          setBusy(true); setErr(null);
          try {
            const res = await traineeApi.put<{ success: boolean; error?: string }>("/api/v1/trainee/uvm/policies", {
              base_emulation_type: polEmul,
              clpr_id: Number(polClpr),
              cache_mode_enabled: polCache,
              inflow_control_enabled: polInflow,
              load_balance_mode: polLb,
              mp_blade: polBlade,
            });
            if (!res.success) { setErr({ status: 400, message: res.error || "Update failed." }); return; }
            pushToast("success", "Policies Updated", "New defaults will apply to future mappings.");
            await qc.invalidateQueries();
            setPolOpen(false);
          } catch (e) { setErr(toBackendErrorInfo(e)); } finally { setBusy(false); }
        }}
        steps={[{
          label: "Policies",
          content: (
            <table className="sn-summary-table text-[11px]">
              <tbody>
                <tr><th className="w-40">Base Emulation</th><td><select className="sn-select w-40 font-mono" value={polEmul} onChange={(e) => setPolEmul(e.target.value)}>{d.allowed_emulations.map((em) => <option key={em} value={em}>{em}</option>)}</select></td></tr>
                <tr><th>Cache Partition (CLPR)</th><td><input className="sn-input w-24 font-mono" type="number" min={0} max={31} value={polClpr} onChange={(e) => setPolClpr(e.target.value)} /></td></tr>
                <tr><th>Cache Mode</th><td><select className="sn-select w-44" value={polCache ? "ON" : "OFF"} onChange={(e) => setPolCache(e.target.value === "ON")}><option value="OFF">Disable (Sync)</option><option value="ON">Enable (Async)</option></select></td></tr>
                <tr><th>Inflow Control</th><td><select className="sn-select w-44" value={polInflow ? "ON" : "OFF"} onChange={(e) => setPolInflow(e.target.value === "ON")}><option value="OFF">Disable</option><option value="ON">Enable</option></select></td></tr>
                <tr><th>Load Balance Mode</th><td><select className="sn-select w-44" value={polLb} onChange={(e) => setPolLb(e.target.value)}><option value="Normal Round-robin">Normal Round-robin</option><option value="Extended Round-robin">Extended Round-robin</option><option value="Disable">Disable</option></select></td></tr>
                <tr><th>Processor Blade</th><td><select className="sn-select w-32 font-mono" value={polBlade} onChange={(e) => setPolBlade(e.target.value)}>{d.allowed_mp_blades.map((b) => <option key={b} value={b}>{b}</option>)}</select></td></tr>
              </tbody>
            </table>
          ),
        }]}
      />

      {/* Edit Mapped Volume / MP Blade */}
      <WizardDialog
        open={Boolean(editMv)}
        title={`Edit External Volume — ${editMv?.mapping_id ?? ""}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setEditMv(null)}
        submitting={busy}
        error={err}
        widthClass="max-w-[460px]"
        finishLabel="Apply"
        onFinish={async () => {
          if (!editMv) return;
          setBusy(true); setErr(null);
          try {
            const res = await traineeApi.put<{ success: boolean; error?: string }>(`/api/v1/trainee/uvm/volumes/${encodeURIComponent(editMv.mapping_id)}`, {
              cache_mode_enabled: mvCache,
              inflow_control_enabled: mvInflow,
              load_balance_mode: mvLb,
              mp_blade: mvBlade,
            });
            if (!res.success) { setErr({ status: 400, message: res.error || "Update failed." }); return; }
            pushToast("success", "External Volume Updated", editMv.mapping_id);
            await qc.invalidateQueries();
            setEditMv(null);
          } catch (e) { setErr(toBackendErrorInfo(e)); } finally { setBusy(false); }
        }}
        steps={[{
          label: "Properties",
          content: (
            <table className="sn-summary-table text-[11px]">
              <tbody>
                <tr><th className="w-40">Cache Mode</th><td><select className="sn-select w-44" value={mvCache ? "ON" : "OFF"} onChange={(e) => setMvCache(e.target.value === "ON")}><option value="OFF">Disable (Sync)</option><option value="ON">Enable (Async)</option></select></td></tr>
                <tr><th>Inflow Control</th><td><select className="sn-select w-44" value={mvInflow ? "ON" : "OFF"} onChange={(e) => setMvInflow(e.target.value === "ON")}><option value="OFF">Disable</option><option value="ON">Enable</option></select></td></tr>
                <tr><th>Load Balance Mode</th><td><select className="sn-select w-44" value={mvLb} onChange={(e) => setMvLb(e.target.value)}><option value="Normal Round-robin">Normal Round-robin</option><option value="Extended Round-robin">Extended Round-robin</option><option value="Disable">Disable</option></select></td></tr>
                <tr><th>MP Blade</th><td><select className="sn-select w-32 font-mono" value={mvBlade} onChange={(e) => setMvBlade(e.target.value)}>{d.allowed_mp_blades.map((b) => <option key={b} value={b}>{b}</option>)}</select></td></tr>
              </tbody>
            </table>
          ),
        }]}
      />

      {/* Edit External WWN */}
      <WizardDialog
        open={Boolean(wwnTarget)}
        title={`Edit External WWN — ${wwnTarget ? formatWwn(wwnTarget.external_wwn) : ""}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setWwnTarget(null)}
        submitting={busy}
        error={err}
        widthClass="max-w-[440px]"
        finishLabel="Apply"
        onFinish={async () => {
          if (!wwnTarget) return;
          setBusy(true); setErr(null);
          try {
            const res = await traineeApi.put<{ success: boolean; error?: string }>("/api/v1/trainee/uvm/paths/wwn", {
              external_wwn: wwnTarget.external_wwn,
              q_depth: Number(wwnQDepth),
              io_timeout_sec: Number(wwnTimeout),
              path_blockade_watch_sec: Number(wwnWatch),
            });
            if (!res.success) { setErr({ status: 400, message: res.error || "Update failed." }); return; }
            pushToast("success", "External WWN Settings Updated", formatWwn(wwnTarget.external_wwn));
            await qc.invalidateQueries();
            setWwnTarget(null);
          } catch (e) { setErr(toBackendErrorInfo(e)); } finally { setBusy(false); }
        }}
        steps={[{
          label: "Timing & Queue",
          content: (
            <table className="sn-summary-table text-[11px]">
              <tbody>
                <tr><th className="w-44">QDepth (2–128)</th><td><input className="sn-input w-24 font-mono" type="number" min={2} max={128} value={wwnQDepth} onChange={(e) => setWwnQDepth(e.target.value)} /></td></tr>
                <tr><th>I/O Timeout (5–240 s)</th><td><input className="sn-input w-24 font-mono" type="number" min={5} max={240} value={wwnTimeout} onChange={(e) => setWwnTimeout(e.target.value)} /></td></tr>
                <tr><th>Path Blockade Watch (5–180 s)</th><td><input className="sn-input w-24 font-mono" type="number" min={5} max={180} value={wwnWatch} onChange={(e) => setWwnWatch(e.target.value)} /></td></tr>
              </tbody>
            </table>
          ),
        }]}
      />

      {/* Edit Path Group Priority */}
      <WizardDialog
        open={Boolean(editPgTarget)}
        title={`Edit External Path Configuration — ${editPgTarget?.name ?? ""}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setEditPgTarget(null)}
        submitting={busy}
        error={err}
        widthClass="max-w-[540px]"
        finishLabel="Apply"
        onFinish={async () => {
          if (!editPgTarget) return;
          setBusy(true); setErr(null);
          try {
            const res = await traineeApi.put<{ success: boolean; error?: string }>(
              `/api/v1/trainee/uvm/path-groups/${editPgTarget.path_group_id}/paths`,
              { paths: draftPaths.map((p, i) => ({ local_port_id: p.local_port_id, external_wwn: p.external_wwn, priority: i + 1 })) }
            );
            if (!res.success) { setErr({ status: 400, message: res.error || "Update failed." }); return; }
            pushToast("success", "Path Configuration Updated", editPgTarget.name);
            await qc.invalidateQueries();
            setEditPgTarget(null);
          } catch (e) { setErr(toBackendErrorInfo(e)); } finally { setBusy(false); }
        }}
        steps={[{
          label: "Priority & Paths",
          content: (
            <div className="space-y-1.5 text-[11px]">
              <table className="sn-table border border-[#b9bec5]">
                <thead><tr><th>Priority</th><th>Local Port</th><th>External WWN</th><th>Status</th><th>Reorder</th></tr></thead>
                <tbody>
                  {draftPaths.map((p, idx) => (
                    <tr key={`${p.local_port_id}:${p.external_wwn}`}>
                      <td className="font-mono font-semibold">{idx + 1}</td>
                      <td className="font-mono">{p.local_port_id}</td>
                      <td className="font-mono text-[10px]">{formatWwn(p.external_wwn)}</td>
                      <td><StatusOrb status={p.status ?? "Normal"} /></td>
                      <td className="flex gap-1">
                        <button type="button" className="sn-btn-light h-[18px] px-1" disabled={idx === 0} onClick={() => setDraftPaths((prev) => { const n = [...prev]; [n[idx - 1], n[idx]] = [n[idx], n[idx - 1]]; return n; })}><ArrowUp className="size-3" /></button>
                        <button type="button" className="sn-btn-light h-[18px] px-1" disabled={idx === draftPaths.length - 1} onClick={() => setDraftPaths((prev) => { const n = [...prev]; [n[idx + 1], n[idx]] = [n[idx], n[idx + 1]]; return n; })}><ArrowDown className="size-3" /></button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="text-[10px] text-[#5b626c]">Note: Active paths must be disconnected before removal (rd703312.pdf p. 5-12).</p>
            </div>
          ),
        }]}
      />

      {/* Disconnect / Reconnect External Paths Wizard (rd703312.pdf D-35..D-37) */}
      <WizardDialog
        open={Boolean(pathOpMode)}
        title={pathOpMode === "disconnect" ? "Disconnect External Paths" : "Reconnect External Paths"}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setPathOpMode(null)}
        submitting={busy}
        error={err}
        widthClass="max-w-[480px]"
        finishLabel="Apply"
        onFinish={async () => {
          if (!pathOpMode || !pathTargetVal.trim()) return;
          setBusy(true);
          setErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; affected_paths?: number; error?: string }>(
              `/api/v1/trainee/uvm/paths/${pathOpMode}`,
              { mode: pathBy, value: pathTargetVal.trim() }
            );
            if (!res.success) {
              setErr({ status: 400, message: res.error || "Operation failed." });
              return;
            }
            pushToast("success", pathOpMode === "disconnect" ? "External Paths Disconnected" : "External Paths Reconnected", `${res.affected_paths ?? 0} path(s) updated (${pathBy}=${pathTargetVal}).`);
            await qc.invalidateQueries();
            setPathOpMode(null);
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setBusy(false);
          }
        }}
        steps={[{
          label: pathOpMode === "disconnect" ? "Disconnect External Paths" : "Reconnect External Paths",
          canProceed: Boolean(pathTargetVal.trim()),
          content: (
            <div className="space-y-2.5 text-[11px]">
              <p className="text-[#454b54]">
                Select disconnecting/reconnecting method: by local system port or by external storage port WWN (rd703312.pdf pp. 5-9..5-10, D-35).
              </p>
              <div className="space-y-1.5 border border-[#b9bec5] bg-white p-2">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" checked={pathBy === "port"} onChange={() => { setPathBy("port"); setPathTargetVal(d.paths[0]?.local_port_id ?? ""); }} />
                  <span><strong>By Ports</strong> (default): all external paths on local port</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" checked={pathBy === "wwn"} onChange={() => { setPathBy("wwn"); setPathTargetVal(d.paths[0]?.external_wwn ?? ""); }} />
                  <span><strong>By External WWNs</strong>: all external paths to target WWN</span>
                </label>
              </div>
              <table className="sn-summary-table">
                <tbody>
                  <tr>
                    <th className="w-36">{pathBy === "port" ? "Local Port ID" : "External WWN"}</th>
                    <td>
                      <select className="sn-select w-64 font-mono" value={pathTargetVal} onChange={(e) => setPathTargetVal(e.target.value)}>
                        {pathBy === "port"
                          ? Array.from(new Set(d.paths.map((p) => p.local_port_id))).map((pid) => (
                              <option key={pid} value={pid}>{pid}</option>
                            ))
                          : Array.from(new Set(d.paths.map((p) => p.external_wwn))).map((w) => (
                              <option key={w} value={w}>{formatWwn(w)}</option>
                            ))}
                      </select>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          ),
        }]}
      />

      {/* View External LUN Properties Dialog (rd703312.pdf p. D-41..D-43) */}
      <WizardDialog
        open={propsOpen && Boolean(propsData)}
        title={`View External LUN Properties — ${propsData?.mapping.mapping_id ?? ""}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setPropsOpen(false)}
        widthClass="max-w-[720px]"
        finishLabel="Close"
        onFinish={() => setPropsOpen(false)}
        steps={[{
          label: "LUN & Path Properties",
          content: propsData ? (
            <div className="space-y-2.5 text-[11px]">
              <table className="sn-summary-table">
                <tbody>
                  <tr>
                    <th className="w-36">External System</th><td className="font-mono">{propsData.external_system}</td>
                    <th className="w-32">Status</th><td><StatusOrb status={propsData.mapping.status} /></td>
                  </tr>
                  <tr>
                    <th>Local LDEV</th><td className="font-mono">{propsData.ldev_hex ?? "None"} (ExG {propsData.mapping.exg_id})</td>
                    <th>Emulation</th><td className="font-mono">{propsData.mapping.emulation_type}</td>
                  </tr>
                  <tr>
                    <th>Usable Capacity</th><td className="font-mono">{formatBytes(propsData.mapping.capacity_bytes)}</td>
                    <th>Control Info Area</th><td className="font-mono">{propsData.control_info_blocks.toLocaleString()} blocks</td>
                  </tr>
                  <tr>
                    <th>Write Mode</th><td colSpan={3}>{propsData.mapping.write_mode_summary}</td>
                  </tr>
                  <tr>
                    <th>Path Group / Mode</th><td className="font-mono">{propsData.path_group} / {propsData.mapping.path_mode}</td>
                    <th>LB / MP Blade</th><td className="font-mono">{propsData.mapping.load_balance_mode} / {propsData.mapping.mp_blade}</td>
                  </tr>
                </tbody>
              </table>
              <div>
                <div className="font-semibold mb-1">External Paths ({propsData.external_paths.length})</div>
                <table className="sn-table border border-[#b9bec5]">
                  <thead><tr><th>Pri</th><th>Port</th><th>External WWN</th><th>Status</th><th>QDepth</th><th>I/O TO</th><th>Watch</th></tr></thead>
                  <tbody>
                    {propsData.external_paths.map((ep) => (
                      <tr key={ep.path_id}>
                        <td className="font-mono font-semibold">{ep.priority}</td>
                        <td className="font-mono">{ep.local_port_id}</td>
                        <td className="font-mono text-[10px]">{formatWwn(ep.external_wwn)}</td>
                        <td><StatusOrb status={ep.status} /></td>
                        <td className="font-mono">{ep.q_depth}</td>
                        <td className="font-mono">{ep.io_timeout_sec}s</td>
                        <td className="font-mono">{ep.path_blockade_watch_sec}s</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div>
                <div className="font-semibold mb-1">Host LU Paths ({propsData.host_lu_paths.length}) — {propsData.host_io_ready ? "Host I/O Ready" : "No Host I/O Path"}</div>
                {propsData.host_lu_paths.length === 0 ? (
                  <div className="text-[#8d949e] text-[10px]">No local Target port LU paths defined. Set an LU path in Logical Devices before host I/O (rd703312.pdf p. 4-11).</div>
                ) : (
                  <div className="flex flex-wrap gap-1">
                    {propsData.host_lu_paths.map((lp, i) => (
                      <span key={i} className="font-mono text-[10px] border border-[#a5cca9] bg-[#eef8ef] px-1.5 py-0.5">
                        {lp.port_id}:{lp.host_group_id} ({lp.host_group_name}) LUN {lp.lun_id}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : null,
        }]}
      />

      {/* Delete External Paths Dialog (reusing Delete LUN Paths pattern from Logical Devices) */}
      <WizardDialog
        open={delPathsOpen}
        title="Delete External Paths"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => { setDelPathsOpen(false); setErr(null); }}
        submitting={busy}
        error={err}
        danger
        widthClass="max-w-[660px]"
        finishLabel="Apply"
        onFinish={async () => {
          setBusy(true);
          setErr(null);
          try {
            const payload = deleteAllExtPaths
              ? { delete_all: true }
              : { path_ids: delPathSelectedIds };
            const res = await traineeApi.post<{
              success: boolean;
              deleted_count?: number;
              error?: string;
            }>("/api/v1/trainee/uvm/paths/delete", payload);
            if (!res.success) {
              setErr({ status: 400, message: res.error || "Delete External Paths failed." });
              return;
            }
            recordTask({
              interface: "TRAINEE",
              operation: "Delete External Paths",
              target: `${res.deleted_count ?? 0} path(s)`,
              status: "Completed",
              message: `Deleted ${res.deleted_count ?? 0} disconnected external path(s).`,
            });
            pushToast("success", "External Paths Deleted", `Removed ${res.deleted_count ?? 0} path(s).`);
            setSelectedPathIds([]);
            await qc.invalidateQueries();
            setDelPathsOpen(false);
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setBusy(false);
          }
        }}
        steps={[
          {
            label: "Confirm External Paths",
            canProceed: deleteAllExtPaths || delPathSelectedIds.length > 0,
            content: (
              <div className="space-y-2 text-[11px]">
                <p className="text-[#454b54]">
                  Select disconnected external paths to delete. Active paths (<strong>Normal</strong>) must be disconnected first, and path groups backing mapped volumes must retain at least one path.
                </p>
                <label className="inline-flex items-center gap-2 font-semibold cursor-pointer">
                  <input
                    type="checkbox"
                    checked={deleteAllExtPaths}
                    onChange={(e) => setDeleteAllExtPaths(e.target.checked)}
                  />
                  Delete all defined external paths
                </label>
                {!deleteAllExtPaths && (
                  <div className="max-h-56 overflow-y-auto sn-scrollbar border border-[#b9bec5] bg-white">
                    <table className="sn-table">
                      <thead>
                        <tr>
                          <th className="w-8"></th>
                          <th>Path Group</th>
                          <th>Local Port</th>
                          <th>External WWN</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {d.paths.map((ep) => {
                          const checked = delPathSelectedIds.includes(ep.path_id);
                          return (
                            <tr
                              key={ep.path_id}
                              className={`cursor-pointer ${checked ? "sn-row-selected" : ""}`}
                              onClick={() =>
                                setDelPathSelectedIds((prev) =>
                                  checked ? prev.filter((x) => x !== ep.path_id) : [...prev, ep.path_id]
                                )
                              }
                            >
                              <td><input type="checkbox" checked={checked} readOnly /></td>
                              <td className="font-mono">{ep.path_group_name || ep.path_group_id}</td>
                              <td className="font-mono font-semibold">{ep.local_port_id}</td>
                              <td className="font-mono text-[10px]">{formatWwn(ep.external_wwn)}</td>
                              <td><StatusOrb status={ep.status} /></td>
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

      {/* Delete External Volumes 2-Question Wizard (rd703312.pdf p. 5-23, D-33) */}
      <WizardDialog
        open={Boolean(delMv)}
        title="Delete External Volumes"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => { setDelMv(null); setErr(null); }}
        submitting={busy}
        error={err}
        widthClass="max-w-[560px]"
        finishLabel="Apply Delete"
        onFinish={async () => {
          if (!delMv) return;
          if (delDisconnectedAns === "no" && delForceNoDestageAns !== "yes") {
            setErr({
              status: 400,
              message: "Cannot continue while volume is not disconnected and 'No' is selected for deleting without cache destage (rd703312.pdf p. 5-23).",
            });
            return;
          }
          setBusy(true);
          setErr(null);
          try {
            const forceFlag = delDisconnectedAns === "no" && delForceNoDestageAns === "yes";
            const url = `/api/v1/trainee/uvm/volumes/${encodeURIComponent(delMv.mapping_id)}?force_without_destage=${forceFlag}`;
            const res = await traineeApi.delete<{ success: boolean; error?: string }>(url);
            if (!res.success) { setErr({ status: 400, message: res.error || "Delete failed." }); return; }
            pushToast("success", "Mapping Deleted", delMv.mapping_id);
            setSelectedMapped(null);
            await qc.invalidateQueries();
            setDelMv(null);
          } catch (e) { setErr(toBackendErrorInfo(e)); } finally { setBusy(false); }
        }}
        steps={[{
          label: "Delete External Volumes",
          canProceed: delDisconnectedAns === "yes" || delForceNoDestageAns === "yes",
          content: delMv ? (
            <div className="space-y-2.5 text-[11px]">
              <p className="text-[#454b54]">
                The following external volume will be unmapped from the local storage system. Data on the external array is not deleted. Answer both questions below before continuing (rd703312.pdf p. D-33).
              </p>
              <table className="sn-summary-table">
                <tbody>
                  <tr>
                    <th className="w-36">ExG / LDEV</th><td className="font-mono">E{delMv.exg_id} / {delMv.ldev_id !== null ? formatLdevSn(delMv.ldev_id) : "None"}</td>
                    <th className="w-28">Status</th><td><StatusOrb status={delMv.status} /></td>
                  </tr>
                </tbody>
              </table>
              <div className="border border-[#c9b37e] bg-[#fdf9ef] p-2.5 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">1. Have you already disconnected external volume of above table?</span>
                  <div className="space-x-3 shrink-0">
                    <label className="inline-flex items-center gap-1 cursor-pointer"><input type="radio" checked={delDisconnectedAns === "yes"} onChange={() => { setDelDisconnectedAns("yes"); setDelForceNoDestageAns("no"); }} /> Yes</label>
                    <label className="inline-flex items-center gap-1 cursor-pointer"><input type="radio" checked={delDisconnectedAns === "no"} onChange={() => setDelDisconnectedAns("no")} /> No</label>
                  </div>
                </div>
                {delDisconnectedAns === "no" && (
                  <div className="border-t border-[#e0cfa0] pt-2 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[#7c2d12]">2. Execute Delete External Volumes without writing cache data to the volume?</span>
                      <div className="space-x-3 shrink-0">
                        <label className="inline-flex items-center gap-1 cursor-pointer"><input type="radio" checked={delForceNoDestageAns === "yes"} onChange={() => setDelForceNoDestageAns("yes")} /> Yes</label>
                        <label className="inline-flex items-center gap-1 cursor-pointer"><input type="radio" checked={delForceNoDestageAns === "no"} onChange={() => setDelForceNoDestageAns("no")} /> No</label>
                      </div>
                    </div>
                    <div className="text-[10px] text-[#9c1b1b]">
                      Warning: When Yes is selected, data remaining in cache memory is not guaranteed (rd703312.pdf p. 5-23).
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : null,
        }]}
      />
    </div>
  );
}
