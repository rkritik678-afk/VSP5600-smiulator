import { useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Settings2, Trash2, Cable, Network, UserPlus } from "lucide-react";
import {
  useHostModesQuery,
  useHostsQuery,
  useHostSimulatorQuery,
  useOverviewQuery,
  usePortsQuery,
  useStorageQuery,
} from "@/api/queries";
import { traineeApi } from "@/api/client";
import type { HostGroupItem, PortItem } from "@/api/types";
import { formatLdevSn, formatWwn, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";
import { ConfirmDialog, WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

type SanTab = "HOST_GROUPS" | "HOSTS" | "PORTS" | "LOGIN_WWNS" | "HOST_SIM";

interface StagedHost {
  wwn: string;
  host_name: string;
}

export function SanPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, consumeSubTabHint, triggerAction, clearQuickAction } = useConsole();
  const overview = useOverviewQuery();
  const ports = usePortsQuery();
  const hosts = useHostsQuery();
  const hostModes = useHostModesQuery();
  const hostSim = useHostSimulatorQuery();
  const storage = useStorageQuery();

  const [tab, setTab] = useState<SanTab>("HOST_GROUPS");
  const [selectedPortIds, setSelectedPortIds] = useState<string[]>([]);
  const [selectedHgIds, setSelectedHgIds] = useState<string[]>([]);
  const [selectedHg, setSelectedHg] = useState<HostGroupItem | null>(null);

  // Edit Ports wizard (rk_10.jpg)
  const [editPortOpen, setEditPortOpen] = useState(false);
  const [editPortStep, setEditPortStep] = useState(0);
  const [chkAttr, setChkAttr] = useState(false);
  const [valAttr, setValAttr] = useState("Target");
  const [chkSec, setChkSec] = useState(false);
  const [valSec, setValSec] = useState(true);
  const [chkSpeed, setChkSpeed] = useState(false);
  const [valSpeed, setValSpeed] = useState("Auto");
  const [chkFabric, setChkFabric] = useState(false);
  const [valFabric, setValFabric] = useState(true);
  const [chkConn, setChkConn] = useState(false);
  const [valConn, setValConn] = useState("P-to-P");
  const [chkState, setChkState] = useState(false);
  const [valState, setValState] = useState("NORMAL");

  // Create Host Group dual-pane wizard (SOP PDF pp.5-8)
  const [hgOpen, setHgOpen] = useState(false);
  const [hgStep, setHgStep] = useState(0);
  const [hgName, setHgName] = useState("");
  const [hgMode, setHgMode] = useState("00");
  const [hgHmos, setHgHmos] = useState<number[]>([]);
  const [hgPorts, setHgPorts] = useState<string[]>([]);
  const [hgStagedHosts, setHgStagedHosts] = useState<StagedHost[]>([]);
  const [newHostOpen, setNewHostOpen] = useState(false);
  const [newHostWwn, setNewHostWwn] = useState("");
  const [newHostName, setNewHostName] = useState("");
  const [hgTaskName, setHgTaskName] = useState("CreateHostGroup");

  // Edit Host Group dialog
  const [editHgTarget, setEditHgTarget] = useState<HostGroupItem | null>(null);
  const [editHgName, setEditHgName] = useState("");
  const [editHgMode, setEditHgMode] = useState("00");
  const [editHgHmos, setEditHgHmos] = useState<number[]>([]);

  // Delete Host Group confirm
  const [delHgTarget, setDelHgTarget] = useState<HostGroupItem | null>(null);

  // Map LUN wizard
  const [mapOpen, setMapOpen] = useState(false);
  const [mapPort, setMapPort] = useState("CL1-A");
  const [mapHgId, setMapHgId] = useState("0");
  const [mapLunId, setMapLunId] = useState("");
  const [mapLdevId, setMapLdevId] = useState("0");

  // Register Initiator WWN dialog
  const [initOpen, setInitOpen] = useState(false);
  const [initPort, setInitPort] = useState("CL1-A");
  const [initHgId, setInitHgId] = useState("0");
  const [initWwn, setInitWwn] = useState("100000109B000099");

  const [submitting, setSubmitting] = useState(false);
  const [dialogErr, setDialogErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  useEffect(() => {
    const hint = consumeSubTabHint();
    if (hint && ["HOST_GROUPS", "HOSTS", "PORTS", "LOGIN_WWNS", "HOST_SIM"].includes(hint)) {
      setTab(hint as SanTab);
    }
  }, [consumeSubTabHint]);

  useEffect(() => {
    if (triggerAction === "map-lun") {
      clearQuickAction();
      setTab("HOST_GROUPS");
      setDialogErr(null);
      setMapOpen(true);
    } else if (triggerAction === "create-hg") {
      clearQuickAction();
      setTab("HOST_GROUPS");
      openCreateHg();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [triggerAction]);

  const openCreateHg = () => {
    setHgName("");
    setHgMode("00");
    setHgHmos([]);
    setHgPorts([]);
    setHgStagedHosts([]);
    setHgTaskName(`CreateHG_${new Date().toISOString().slice(11, 19).replace(/:/g, "")}`);
    setHgStep(0);
    setDialogErr(null);
    setHgOpen(true);
  };

  const openEditPorts = (rows: PortItem[]) => {
    const first = rows[0];
    setChkAttr(false);
    setValAttr(first?.port_attribute ?? "Target");
    setChkSec(false);
    setValSec(first?.port_security_enabled ?? true);
    setChkSpeed(false);
    setValSpeed(first?.speed ?? "Auto");
    setChkFabric(false);
    setValFabric(first?.fabric_mode ?? true);
    setChkConn(false);
    setValConn(first?.connection_type ?? "P-to-P");
    setChkState(false);
    setValState(first?.status === "NORMAL" ? "NORMAL" : "BLOCKED");
    setEditPortStep(0);
    setDialogErr(null);
    setEditPortOpen(true);
  };

  const loginWwnRows = useMemo(() => {
    const rows: Array<{
      id: string;
      port_id: string;
      host_group_id: number;
      host_group_name: string;
      wwn: string;
      host_mode: string;
      status: string;
      connected_paths: number;
      total_paths: number;
      reason: string;
    }> = [];
    for (const hg of hosts.data ?? []) {
      const statusByWwn = new Map(
        (hg.initiator_statuses ?? []).map((s) => [s.wwn.toUpperCase(), s])
      );
      for (const wwn of hg.initiator_wwns ?? []) {
        const st = statusByWwn.get(wwn.toUpperCase());
        rows.push({
          id: `${hg.port_id}:${hg.host_group_id}:${wwn}`,
          port_id: hg.port_id,
          host_group_id: hg.host_group_id,
          host_group_name: hg.host_group_name,
          wwn,
          host_mode: hg.host_mode,
          status: st?.status ?? "Logged Out",
          connected_paths: st?.connected_paths ?? 0,
          total_paths: st?.total_paths ?? 0,
          reason: st?.reason ?? "No connected paths",
        });
      }
    }
    return rows;
  }, [hosts.data]);

  const currentModeInfo = useMemo(
    () => (hostModes.data?.host_modes ?? []).find((m) => m.code === hgMode),
    [hostModes.data, hgMode]
  );
  const availableHmosForMode = useMemo(() => {
    const supported = new Set(currentModeInfo?.supported_hmos ?? []);
    return (hostModes.data?.host_mode_options ?? []).filter((h) => supported.has(h.hmo_id));
  }, [hostModes.data, currentModeInfo]);

  if (ports.isLoading || hosts.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Ports / Host Groups" breadcrumbs={["VSP 5600", "Ports / Host Groups"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (ports.isError || hosts.isError) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Ports / Host Groups" breadcrumbs={["VSP 5600", "Ports / Host Groups"]} onRefresh={() => { void ports.refetch(); void hosts.refetch(); }} />
        <StateMessage kind="error" onRetry={() => { void ports.refetch(); void hosts.refetch(); }} />
      </div>
    );
  }

  const portRows = ports.data ?? [];
  const hgRows = hosts.data ?? [];
  const targetPorts = portRows.filter((p) => p.port_attribute !== "External");
  const extPortCount = portRows.filter((p) => p.port_attribute === "External").length;
  const totalLuns = hgRows.reduce((a, h) => a + (h.lun_mappings?.length ?? 0), 0);
  const selectedPortsList = portRows.filter((p) => selectedPortIds.includes(p.port_id));
  const selectedHgRow = selectedHgIds.length === 1 ? hgRows.find((h) => `${h.port_id}:${h.host_group_id}` === selectedHgIds[0]) ?? null : null;
  const activeHg = selectedHg
    ? hgRows.find((h) => h.port_id === selectedHg.port_id && h.host_group_id === selectedHg.host_group_id) ?? null
    : null;

  const portCols: GridColumn<PortItem>[] = [
    { key: "port_id", header: "Port ID", width: "86px", sortable: true, render: (r) => <span className="font-mono font-semibold text-[#1453a6]">{r.port_id}</span> },
    { key: "protocol", header: "Type", width: "68px", sortable: true, render: (r) => <span className="font-mono">{r.protocol}</span> },
    { key: "status", header: "Status", width: "92px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "port_attribute", header: "Attribute", width: "105px", sortable: true, render: (r) => <StatusPill status={r.port_attribute ?? "Target"} tone={r.port_attribute === "External" ? "warning" : "info"} /> },
    { key: "port_security_enabled", header: "Port Security", width: "98px", render: (r) => <span>{r.port_security_enabled === false ? "Disabled" : "Enabled"}</span> },
    { key: "speed", header: "Speed", width: "76px", align: "right", render: (r) => <span className="font-mono">{r.speed ?? `${r.speed_gbps}G`}</span> },
    { key: "fabric_mode", header: "Fabric", width: "64px", align: "center", render: (r) => <span className="font-mono">{r.fabric_mode === false ? "OFF" : "ON"}</span> },
    { key: "connection_type", header: "Topology", width: "78px", render: (r) => <span className="font-mono">{r.connection_type ?? "P-to-P"}</span> },
    { key: "wwn", header: "WWN", sortable: true, render: (r) => <span className="font-mono text-[10px]">{formatWwn(r.wwn)}</span> },
    { key: "host_group_count", header: "HGs", width: "54px", align: "right", render: (r) => <span className="font-mono">{r.host_group_count}</span> },
  ];

  const hgCols: GridColumn<HostGroupItem>[] = [
    { key: "port_id", header: "Port ID", width: "80px", sortable: true, render: (r) => <span className="font-mono font-semibold">{r.port_id}</span> },
    { key: "host_group_id", header: "HG ID", width: "60px", sortable: true, render: (r) => <span className="font-mono">{r.host_group_id}</span> },
    {
      key: "host_group_name",
      header: "Host Group Name",
      sortable: true,
      render: (r) => (
        <button type="button" className="sn-link font-medium" onClick={(e) => { e.stopPropagation(); setSelectedHg(r); }}>
          {r.host_group_name}
        </button>
      ),
    },
    { key: "host_mode", header: "Host Mode", width: "130px", sortable: true, render: (r) => {
      const m = (hostModes.data?.host_modes ?? []).find((x) => x.code === r.host_mode);
      return <span className="font-mono">{r.host_mode}{m ? ` (${m.name})` : ""}</span>;
    }},
    { key: "hmos", header: "HMOs", width: "130px", render: (r) => <span className="font-mono text-[10px]">{(r.host_mode_options ?? []).join(", ") || "—"}</span> },
    { key: "init_count", header: "Hosts", width: "64px", align: "right", render: (r) => <span className="font-mono">{r.initiator_wwns.length}</span> },
    { key: "lun_count", header: "LUNs", width: "64px", align: "right", render: (r) => <span className="font-mono">{r.lun_mappings.length}</span> },
    {
      key: "login_status",
      header: "Status",
      width: "110px",
      sortable: true,
      render: (r) => <StatusOrb status={r.login_status ?? "Logged Out"} />,
    },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Ports / Host Groups"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Ports / Host Groups"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => { void ports.refetch(); void hosts.refetch(); void hostSim.refetch(); }}
        refreshing={ports.isFetching || hosts.isFetching}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-32">Target Ports</th>
              <td className="font-mono w-16">{targetPorts.length}</td>
              <th className="w-32">External (UVM)</th>
              <td className="font-mono w-16">{extPortCount}</td>
              <th className="w-28">Host Groups</th>
              <td className="font-mono w-16">{hgRows.length}</td>
              <th className="w-28">Login WWNs</th>
              <td className="font-mono w-16">{loginWwnRows.length}</td>
              <th className="w-32">Mapped LUN Paths</th>
              <td className="font-mono">{totalLuns}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <FolderTabs
        activeId={tab}
        onChange={(id) => setTab(id as SanTab)}
        tabs={[
          { id: "HOST_GROUPS", label: "Host Groups", count: hgRows.length },
          { id: "HOSTS", label: "Hosts", count: hostSim.data?.hosts.length ?? 0 },
          { id: "PORTS", label: "Ports", count: portRows.length },
          { id: "LOGIN_WWNS", label: "Login WWNs", count: loginWwnRows.length },
          { id: "HOST_SIM", label: "Host Visibility" },
        ]}
      />

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2 overflow-hidden">
        {tab === "HOST_GROUPS" && (
          <>
            <DataGrid
              data={hgRows}
              columns={hgCols}
              getRowId={(r) => `${r.port_id}:${r.host_group_id}`}
              selectable
              selectedIds={selectedHgIds}
              onSelectionChange={setSelectedHgIds}
              onRowClick={(r) => setSelectedHg(r)}
              activeRowId={activeHg ? `${activeHg.port_id}:${activeHg.host_group_id}` : null}
              filterText={(r) => `${r.port_id} ${r.host_group_name} ${r.host_mode} ${r.initiator_wwns.join(" ")}`}
              toolbar={
                <>
                  <button type="button" className="sn-btn sn-btn-primary" onClick={openCreateHg}>
                    <Plus className="size-3" /> Create Host Groups
                  </button>
                  <button
                    type="button"
                    className="sn-btn"
                    disabled={!selectedHgRow}
                    onClick={() => {
                      if (selectedHgRow) {
                        setDialogErr(null);
                        setEditHgTarget(selectedHgRow);
                        setEditHgName(selectedHgRow.host_group_name);
                        setEditHgMode(selectedHgRow.host_mode);
                        setEditHgHmos([...(selectedHgRow.host_mode_options ?? [])]);
                      }
                    }}
                  >
                    <Settings2 className="size-3" /> Edit Host Group
                  </button>
                  <button
                    type="button"
                    className="sn-btn"
                    onClick={() => { setDialogErr(null); setMapOpen(true); }}
                  >
                    <Cable className="size-3" /> Add LUN Paths
                  </button>
                  <button
                    type="button"
                    className="sn-btn"
                    onClick={() => { setDialogErr(null); setInitOpen(true); }}
                  >
                    <UserPlus className="size-3" /> Register WWN
                  </button>
                  <button
                    type="button"
                    className="sn-btn sn-btn-danger"
                    disabled={!selectedHgRow || selectedHgRow.host_group_id === 0}
                    onClick={() => { if (selectedHgRow) { setDialogErr(null); setDelHgTarget(selectedHgRow); } }}
                  >
                    <Trash2 className="size-3" /> Delete
                  </button>
                </>
              }
            />
            {activeHg && (
              <div className="shrink-0 border border-[#b9bec5] bg-white p-2.5 grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px]">
                <div>
                  <div className="font-semibold mb-1">
                    Registered Initiator WWNs — {activeHg.port_id}:{activeHg.host_group_id} ({activeHg.host_group_name})
                  </div>
                  {activeHg.initiator_wwns.length === 0 ? (
                    <div className="text-[#8d949e] text-[10px]">No initiators registered</div>
                  ) : (
                    <div className="flex flex-wrap gap-1">
                      {activeHg.initiator_wwns.map((w) => {
                        const st = (activeHg.initiator_statuses ?? []).find(
                          (x) => x.wwn.toUpperCase() === w.toUpperCase()
                        );
                        const loggedIn = st?.status === "Logged In";
                        return (
                          <span
                            key={w}
                            title={st?.reason}
                            className={`inline-flex items-center gap-1.5 font-mono text-[10px] border px-1.5 py-0.5 ${
                              loggedIn ? "border-[#a5cca9] bg-[#e7f3e8]" : "border-[#c4c9d0] bg-[#f4f6f8]"
                            }`}
                          >
                            <span>{formatWwn(w)}</span>
                            <StatusOrb status={st?.status ?? "Logged Out"} compact />
                          </span>
                        );
                      })}
                    </div>
                  )}
                </div>
                <div>
                  <div className="font-semibold mb-1">LUN Mappings ({activeHg.lun_mappings.length})</div>
                  {activeHg.lun_mappings.length === 0 ? (
                    <div className="text-[#8d949e] text-[10px]">No LUNs mapped</div>
                  ) : (
                    <div className="flex flex-wrap gap-1">
                      {activeHg.lun_mappings.map((m) => (
                        <span key={m.lun_id} className="inline-flex items-center gap-1.5 font-mono text-[10px] border border-[#a5cca9] bg-[#e7f3e8] px-1.5 py-0.5">
                          <span>LUN {m.lun_id} → LDEV {formatLdevSn(m.ldev_id)}</span>
                          <button
                            type="button"
                            title={`Unmap LUN ${m.lun_id}`}
                            className="text-[#9c1b1b] hover:text-[#5c0d0d] font-bold cursor-pointer"
                            onClick={async () => {
                              const res = await traineeApi.post<{ success: boolean; message?: string; error?: string }>(
                                "/api/v1/trainee/hosts/unmap-lun",
                                { port_id: activeHg.port_id, host_group_id: activeHg.host_group_id, lun_id: m.lun_id }
                              );
                              if (!res.success) {
                                pushToast("error", "Unmap Failed", res.error || "Rejected");
                                return;
                              }
                              pushToast("success", "LUN Unmapped", res.message || `LUN ${m.lun_id} removed`);
                              await qc.invalidateQueries();
                            }}
                          >
                            ×
                          </button>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </>
        )}

        {tab === "PORTS" && (
          <DataGrid
            data={portRows}
            columns={portCols}
            getRowId={(r) => r.port_id}
            selectable
            selectedIds={selectedPortIds}
            onSelectionChange={setSelectedPortIds}
            filterText={(r) => `${r.port_id} ${r.protocol} ${r.status} ${r.port_attribute ?? ""} ${r.wwn}`}
            toolbar={
              <button
                type="button"
                className="sn-btn sn-btn-primary"
                disabled={selectedPortsList.length === 0 || submitting}
                onClick={() => openEditPorts(selectedPortsList)}
              >
                <Settings2 className="size-3" /> Edit Ports
              </button>
            }
          />
        )}

        {tab === "HOSTS" && (
          <div className="border border-[#b9bec5] bg-white overflow-auto sn-scrollbar flex-1">
            <table className="sn-table">
              <thead>
                <tr>
                  <th>Host ID / Name</th>
                  <th>OS Profile</th>
                  <th>HBA WWNs</th>
                  <th className="text-right">Visible Devices</th>
                  <th>Status</th>
                  <th>Multipath State</th>
                </tr>
              </thead>
              <tbody>
                {(hostSim.data?.hosts ?? []).length === 0 ? (
                  <tr><td colSpan={6} className="text-center py-8 text-[#8d949e]">No hosts registered.</td></tr>
                ) : (
                  (hostSim.data?.hosts ?? []).map((h) => (
                    <tr key={h.host_id}>
                      <td className="font-mono font-semibold">{h.host_name}</td>
                      <td>{h.os_type}</td>
                      <td className="font-mono text-[10px]">{h.hbas.map((b) => formatWwn(b.port_wwn)).join(", ") || "—"}</td>
                      <td className="text-right font-mono">{h.visible_devices_count}</td>
                      <td><StatusOrb status={h.login_status ?? "Logged Out"} /></td>
                      <td><StatusPill status={h.multipath_status} /></td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {tab === "LOGIN_WWNS" && (
          <DataGrid
            data={loginWwnRows}
            getRowId={(r) => r.id}
            filterText={(r) => `${r.port_id} ${r.host_group_name} ${r.wwn} ${r.status} ${r.reason}`}
            columns={[
              { key: "wwn", header: "HBA WWN", sortable: true, render: (r) => <span className="font-mono font-semibold">{formatWwn(r.wwn)}</span> },
              { key: "port_id", header: "Port ID", width: "90px", render: (r) => <span className="font-mono">{r.port_id}</span> },
              { key: "host_group_name", header: "Host Group", render: (r) => <span>{r.host_group_name} ({r.host_group_id})</span> },
              { key: "host_mode", header: "Host Mode", width: "90px", render: (r) => <span className="font-mono">{r.host_mode}</span> },
              { key: "paths", header: "Connected Paths", width: "115px", align: "center", render: (r) => <span className="font-mono">{r.connected_paths} / {r.total_paths}</span> },
              { key: "status", header: "Status", width: "110px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
              { key: "reason", header: "Connectivity Detail", render: (r) => <span className="text-[10.5px] text-[#4e5560]">{r.reason}</span> },
            ]}
          />
        )}

        {tab === "HOST_SIM" && (
          <div className="flex-1 overflow-y-auto sn-scrollbar space-y-2.5">
            {(hostSim.data?.hosts ?? []).length === 0 ? (
              <StateMessage kind="empty" message="No host simulator nodes configured." />
            ) : (
              (hostSim.data?.hosts ?? []).map((h) => (
                <div key={h.host_id} className="border border-[#b9bec5] bg-white">
                  <div className="flex items-center justify-between bg-[#e9ecef] border-b border-[#c5c9cf] px-3 py-1.5 text-[11px]">
                    <div className="flex items-center gap-2">
                      <Network className="size-3.5 text-[#1f5fb8]" />
                      <span className="font-semibold">{h.host_name}</span>
                      <span className="font-mono text-[10px] text-[#5b626c]">({h.host_id} · {h.os_type})</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px]">Visible Devices: <strong>{h.visible_devices_count}</strong></span>
                      <StatusPill status={h.multipath_status} />
                    </div>
                  </div>
                  <div className="p-2.5 grid grid-cols-1 lg:grid-cols-2 gap-3 text-[11px]">
                    <div>
                      <div className="font-semibold mb-1 text-[10px] uppercase text-[#5b626c]">HBAs ({h.hbas.length})</div>
                      <table className="sn-table">
                        <thead><tr><th>HBA ID</th><th>WWN</th><th>Status</th></tr></thead>
                        <tbody>
                          {h.hbas.map((hba) => (
                            <tr key={hba.hba_id}>
                              <td className="font-mono">{hba.hba_id}</td>
                              <td className="font-mono">{formatWwn(hba.port_wwn || hba.wwn)}</td>
                              <td><StatusOrb status={hba.status} /></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div>
                      <div className="font-semibold mb-1 text-[10px] uppercase text-[#5b626c]">Multipath Entries ({h.paths.length})</div>
                      <table className="sn-table">
                        <thead><tr><th>Port</th><th>LDEV</th><th>ALUA</th><th>Status</th></tr></thead>
                        <tbody>
                          {h.paths.length === 0 ? (
                            <tr><td colSpan={4} className="text-center text-[#8d949e] py-2">No active paths</td></tr>
                          ) : (
                            h.paths.map((p) => (
                              <tr key={p.path_id}>
                                <td className="font-mono">{p.port_id}</td>
                                <td className="font-mono">{formatLdevSn(p.ldev_id)}</td>
                                <td>{p.is_preferred ? "Active/Opt" : "Non-Opt"}</td>
                                <td><StatusOrb status={p.status} /></td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>

      {/* Edit Ports 2-Step Wizard (matching rk_10.jpg & Senior Engineer feedback) */}
      <WizardDialog
        open={editPortOpen}
        title={`Edit Ports (${selectedPortsList.map((p) => p.port_id).join(", ")})`}
        currentStep={editPortStep}
        onStepChange={setEditPortStep}
        onClose={() => setEditPortOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[540px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const payload: Record<string, unknown> = { port_ids: selectedPortsList.map((p) => p.port_id) };
            if (chkAttr) payload.port_attribute = valAttr;
            if (chkSec) payload.port_security_enabled = valSec;
            if (chkSpeed) payload.speed = valSpeed;
            if (chkFabric) payload.fabric_mode = valFabric;
            if (chkConn) payload.connection_type = valConn;
            if (chkState) payload.state = valState;
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/ports/edit", payload);
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Edit Ports rejected." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: "Edit Ports", target: selectedPortsList.map((p) => p.port_id).join(", "), status: "Completed", message: "Updated port properties." });
            pushToast("success", "Ports Updated", selectedPortsList.map((p) => p.port_id).join(", "));
            await qc.invalidateQueries();
            setEditPortOpen(false);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Edit Ports",
            canProceed: chkAttr || chkSec || chkSpeed || chkFabric || chkConn || chkState,
            content: (
              <div className="space-y-2 text-[11px]">
                <p className="text-[#454b54]">Check the box next to each property you want to modify on the selected port(s). Setting Attribute to <strong>External</strong> requires releasing LU paths first (UVM Guide p. 4-2).</p>
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th className="w-44"><label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={chkAttr} onChange={(e) => setChkAttr(e.target.checked)} /> Port Attribute</label></th>
                      <td>
                        <select className="sn-select w-44" disabled={!chkAttr} value={valAttr} onChange={(e) => setValAttr(e.target.value)}>
                          <option value="Target">Target</option>
                          <option value="Bidirectional">Bidirectional</option>
                          <option value="Initiator">Initiator</option>
                          <option value="RCU Target">RCU Target</option>
                          <option value="External">External (UVM)</option>
                        </select>
                      </td>
                    </tr>
                    <tr>
                      <th><label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={chkSec} onChange={(e) => setChkSec(e.target.checked)} /> Port Security</label></th>
                      <td className="space-x-4">
                        <label className="inline-flex items-center gap-1"><input type="radio" disabled={!chkSec} checked={valSec} onChange={() => setValSec(true)} /> Enable</label>
                        <label className="inline-flex items-center gap-1"><input type="radio" disabled={!chkSec} checked={!valSec} onChange={() => setValSec(false)} /> Disable</label>
                      </td>
                    </tr>
                    <tr>
                      <th><label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={chkSpeed} onChange={(e) => setChkSpeed(e.target.checked)} /> Port Speed</label></th>
                      <td>
                        <select className="sn-select w-44" disabled={!chkSpeed} value={valSpeed} onChange={(e) => setValSpeed(e.target.value)}>
                          <option value="Auto">Auto</option>
                          <option value="8G">8 Gbps</option>
                          <option value="16G">16 Gbps</option>
                          <option value="32G">32 Gbps</option>
                        </select>
                      </td>
                    </tr>
                    <tr>
                      <th><label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={chkFabric} onChange={(e) => setChkFabric(e.target.checked)} /> Fabric</label></th>
                      <td className="space-x-4">
                        <label className="inline-flex items-center gap-1"><input type="radio" disabled={!chkFabric} checked={valFabric} onChange={() => setValFabric(true)} /> ON</label>
                        <label className="inline-flex items-center gap-1"><input type="radio" disabled={!chkFabric} checked={!valFabric} onChange={() => setValFabric(false)} /> OFF</label>
                      </td>
                    </tr>
                    <tr>
                      <th><label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={chkConn} onChange={(e) => setChkConn(e.target.checked)} /> Connection Type</label></th>
                      <td>
                        <select className="sn-select w-44" disabled={!chkConn} value={valConn} onChange={(e) => setValConn(e.target.value)}>
                          <option value="P-to-P">P-to-P</option>
                          <option value="FC-AL">FC-AL</option>
                        </select>
                      </td>
                    </tr>
                    <tr>
                      <th><label className="inline-flex items-center gap-1.5 cursor-pointer"><input type="checkbox" checked={chkState} onChange={(e) => setChkState(e.target.checked)} /> Port State</label></th>
                      <td>
                        <select className="sn-select w-44" disabled={!chkState} value={valState} onChange={(e) => setValState(e.target.value)}>
                          <option value="NORMAL">Online (NORMAL)</option>
                          <option value="BLOCKED">Offline (BLOCKED)</option>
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
                  <tr><th className="w-40">Target Ports</th><td className="font-mono font-semibold">{selectedPortsList.map((p) => p.port_id).join(", ")}</td></tr>
                  {chkAttr && <tr><th>Port Attribute</th><td className="font-mono">{valAttr}</td></tr>}
                  {chkSec && <tr><th>Port Security</th><td>{valSec ? "Enable" : "Disable"}</td></tr>}
                  {chkSpeed && <tr><th>Port Speed</th><td className="font-mono">{valSpeed}</td></tr>}
                  {chkFabric && <tr><th>Fabric</th><td className="font-mono">{valFabric ? "ON" : "OFF"}</td></tr>}
                  {chkConn && <tr><th>Connection Type</th><td className="font-mono">{valConn}</td></tr>}
                  {chkState && <tr><th>Port State</th><td className="font-mono">{valState}</td></tr>}
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Create Host Groups Dual-Pane Wizard (SOP PDF pp.5-8) */}
      <WizardDialog
        open={hgOpen}
        title="Create Host Groups"
        currentStep={hgStep}
        onStepChange={setHgStep}
        onClose={() => setHgOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[780px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/host-groups/create", {
              name: hgName.trim(),
              port_ids: hgPorts,
              host_mode: hgMode,
              host_mode_options: hgHmos,
              hosts: hgStagedHosts,
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Host Group creation failed." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: hgTaskName || "Create Host Group", target: `${hgName} (${hgPorts.join(",")})`, status: "Completed", message: `HM=${hgMode}, HMOs=[${hgHmos.join(",")}], Hosts=${hgStagedHosts.length}` });
            pushToast("success", "Host Groups Created", `${hgName} on ${hgPorts.join(", ")}`);
            await qc.invalidateQueries();
            setHgOpen(false);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Create Host Groups",
            canProceed: Boolean(hgName.trim()) && hgPorts.length > 0,
            content: (
              <div className="space-y-2 text-[11px]">
                <div className="grid grid-cols-1 md:grid-cols-[1.2fr_1fr] gap-2.5">
                  <div className="space-y-2">
                    <table className="sn-summary-table">
                      <tbody>
                        <tr>
                          <th className="w-32">Host Group Name</th>
                          <td><input className="sn-input w-full font-mono" value={hgName} onChange={(e) => setHgName(e.target.value)} placeholder="e.g. APP_CLUSTER_01" /></td>
                        </tr>
                        <tr>
                          <th>Host Mode</th>
                          <td>
                            <select className="sn-select w-full" value={hgMode} onChange={(e) => { setHgMode(e.target.value); setHgHmos([]); }}>
                              {(hostModes.data?.host_modes ?? []).map((m) => (
                                <option key={m.code} value={m.code}>{m.code} ({m.name})</option>
                              ))}
                            </select>
                          </td>
                        </tr>
                      </tbody>
                    </table>

                    {/* SOP Preset bar */}
                    <div className="border border-[#c5c9cf] bg-[#f4f6f8] p-1.5 text-[10px]">
                      <div className="font-semibold mb-1">SOP Quick-Reference Presets:</div>
                      <div className="flex flex-wrap gap-1">
                        {(hostModes.data?.sop_presets ?? []).map((pr) => (
                          <button
                            key={pr.label}
                            type="button"
                            className="sn-btn-light h-[18px] px-1.5 text-[9.5px]"
                            onClick={() => {
                              setHgMode(pr.sim_mode);
                              const valid = new Set(hostModes.data?.host_modes.find((m) => m.code === pr.sim_mode)?.supported_hmos ?? []);
                              setHgHmos(pr.recommended_hmos.filter((id) => valid.has(id)));
                            }}
                          >
                            {pr.label}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="border border-[#b9bec5] bg-white p-1.5">
                      <div className="font-semibold text-[10.5px] mb-1">Host Mode Options ({hgHmos.length} selected)</div>
                      <div className="max-h-24 overflow-y-auto sn-scrollbar space-y-0.5">
                        {availableHmosForMode.map((h) => (
                          <label key={h.hmo_id} className="flex items-center gap-1.5 text-[10px] cursor-pointer">
                            <input
                              type="checkbox"
                              checked={hgHmos.includes(h.hmo_id)}
                              onChange={(e) => setHgHmos((prev) => e.target.checked ? [...prev, h.hmo_id] : prev.filter((x) => x !== h.hmo_id))}
                            />
                            <span className="font-mono font-semibold w-7">{h.hmo_id}</span>
                            <span className="truncate" title={h.description}>{h.name}</span>
                          </label>
                        ))}
                      </div>
                    </div>

                    <div className="border border-[#b9bec5] bg-white p-1.5">
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-semibold text-[10.5px]">Hosts / WWNs ({hgStagedHosts.length})</span>
                        <button type="button" className="sn-btn-light h-[19px] text-[10px]" onClick={() => { setNewHostWwn(""); setNewHostName(""); setNewHostOpen(true); }}>
                          <Plus className="size-2.5" /> Add New Host
                        </button>
                      </div>
                      {hgStagedHosts.length === 0 ? (
                        <div className="text-[10px] text-[#8d949e]">Optional: add server HBA WWN(s) now or register later.</div>
                      ) : (
                        <div className="space-y-0.5">
                          {hgStagedHosts.map((h) => (
                            <div key={h.wwn} className="flex items-center justify-between font-mono text-[10px] bg-[#f4f6f8] px-1.5 py-0.5 border border-[#dcdfe4]">
                              <span>{h.host_name} · {formatWwn(h.wwn)}</span>
                              <button type="button" className="text-[#a81c1c] cursor-pointer" onClick={() => setHgStagedHosts((prev) => prev.filter((x) => x.wwn !== h.wwn))}>×</button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Right pane: Ports & Selected Summary */}
                  <div className="space-y-2">
                    <div className="border border-[#b9bec5] bg-white">
                      <div className="bg-[#e9ecef] border-b border-[#c5c9cf] px-2 py-1 font-semibold text-[10.5px]">Available Target Ports</div>
                      <div className="max-h-36 overflow-y-auto sn-scrollbar">
                        <table className="sn-table">
                          <thead><tr><th className="w-7"></th><th>Port</th><th>Security</th><th>Speed</th></tr></thead>
                          <tbody>
                            {targetPorts.map((p) => {
                              const checked = hgPorts.includes(p.port_id);
                              return (
                                <tr key={p.port_id} className={`cursor-pointer ${checked ? "sn-row-selected" : ""}`} onClick={() => setHgPorts((prev) => checked ? prev.filter((x) => x !== p.port_id) : [...prev, p.port_id])}>
                                  <td><input type="checkbox" checked={checked} readOnly /></td>
                                  <td className="font-mono font-semibold">{p.port_id}</td>
                                  <td>{p.port_security_enabled === false ? "Disabled" : "Enabled"}</td>
                                  <td className="font-mono">{p.speed ?? `${p.speed_gbps}G`}</td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    <div className="border border-[#b9bec5] bg-white">
                      <div className="bg-[#3d4045] text-white px-2 py-1 font-semibold text-[10.5px]">Selected Host Groups ({hgPorts.length})</div>
                      <div className="p-1.5 space-y-1 text-[10px]">
                        {hgPorts.length === 0 ? (
                          <div className="text-[#8d949e] py-3 text-center">No Ports Selected</div>
                        ) : (
                          hgPorts.map((pid) => (
                            <div key={pid} className="font-mono border border-[#a5cca9] bg-[#eef8ef] px-2 py-1">
                              <strong>{pid}</strong> · {hgName || "(unnamed)"} · HM {hgMode} · {hgStagedHosts.length} host(s)
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                </div>
                {hostModes.data?.note && (
                  <div className="text-[9.5px] text-[#594318] bg-[#fdf9ef] border border-[#c9b37e] px-2 py-1">{hostModes.data.note}</div>
                )}
              </div>
            ),
          },
          {
            label: "Confirm",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-36">Task Name</th><td><input className="sn-input w-56 font-mono" value={hgTaskName} onChange={(e) => setHgTaskName(e.target.value)} /></td></tr>
                  <tr><th>Host Group Name</th><td className="font-mono font-semibold">{hgName}</td></tr>
                  <tr><th>Ports</th><td className="font-mono">{hgPorts.join(", ")}</td></tr>
                  <tr><th>Host Mode</th><td className="font-mono">{hgMode} ({currentModeInfo?.name})</td></tr>
                  <tr><th>Host Mode Options</th><td className="font-mono">{hgHmos.join(", ") || "Default (none)"}</td></tr>
                  <tr><th>Hosts / WWNs</th><td className="font-mono text-[10px]">{hgStagedHosts.map((h) => `${h.host_name}:${h.wwn}`).join(", ") || "None"}</td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Add New Host sub-dialog (SOP PDF p.6) */}
      <WizardDialog
        open={newHostOpen}
        title="Add New Host"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setNewHostOpen(false)}
        widthClass="max-w-[400px]"
        finishLabel="Add"
        onFinish={() => {
          const clean = newHostWwn.replace(/[:\-\.\s]/g, "").toUpperCase();
          if (!/^[0-9A-F]{16}$/.test(clean)) {
            pushToast("error", "Invalid WWN", "Enter a 16-hex-character Fibre Channel WWPN.");
            return;
          }
          if (hgStagedHosts.some((h) => h.wwn === clean)) {
            pushToast("error", "Duplicate WWN", "This WWN is already staged.");
            return;
          }
          setHgStagedHosts((prev) => [...prev, { wwn: clean, host_name: newHostName.trim() || `HOST_${clean.slice(-4)}` }]);
          setNewHostOpen(false);
        }}
        steps={[
          {
            label: "Server WWN",
            canProceed: Boolean(newHostWwn.trim()),
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-32">HBA WWN (16 hex)</th><td><input className="sn-input w-52 font-mono" value={newHostWwn} onChange={(e) => setNewHostWwn(e.target.value)} placeholder="100000109B123456" /></td></tr>
                  <tr><th>Host Name</th><td><input className="sn-input w-52 font-mono" value={newHostName} onChange={(e) => setNewHostName(e.target.value)} placeholder="SRV_DB01" /></td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Edit Host Group dialog */}
      <WizardDialog
        open={Boolean(editHgTarget)}
        title={`Edit Host Group — ${editHgTarget?.port_id}:${editHgTarget?.host_group_id}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setEditHgTarget(null)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[460px]"
        finishLabel="Apply Changes"
        onFinish={async () => {
          if (!editHgTarget) return;
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.put<{ success: boolean; error?: string }>(
              `/api/v1/trainee/host-groups/${encodeURIComponent(editHgTarget.port_id)}/${editHgTarget.host_group_id}`,
              { name: editHgName.trim(), host_mode: editHgMode, host_mode_options: editHgHmos }
            );
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Update failed." });
              return;
            }
            pushToast("success", "Host Group Updated", `${editHgTarget.port_id}:${editHgTarget.host_group_id}`);
            await qc.invalidateQueries();
            setEditHgTarget(null);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Settings",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-32">Name</th><td><input className="sn-input w-56 font-mono" value={editHgName} onChange={(e) => setEditHgName(e.target.value)} /></td></tr>
                  <tr>
                    <th>Host Mode</th>
                    <td>
                      <select className="sn-select w-56" value={editHgMode} onChange={(e) => { setEditHgMode(e.target.value); setEditHgHmos([]); }}>
                        {(hostModes.data?.host_modes ?? []).map((m) => (
                          <option key={m.code} value={m.code}>{m.code} ({m.name})</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      <ConfirmDialog
        open={Boolean(delHgTarget)}
        title="Delete Host Group"
        description="Deletes the selected host group. Fails if any LUN paths remain mapped."
        targetLabel={delHgTarget ? `${delHgTarget.port_id}:${delHgTarget.host_group_id} (${delHgTarget.host_group_name})` : undefined}
        confirmLabel="Delete Host Group"
        submitting={submitting}
        error={dialogErr}
        onCancel={() => { setDelHgTarget(null); setDialogErr(null); }}
        onConfirm={async () => {
          if (!delHgTarget) return;
          setSubmitting(true);
          try {
            const res = await traineeApi.delete<{ success: boolean; error?: string }>(
              `/api/v1/trainee/host-groups/${encodeURIComponent(delHgTarget.port_id)}/${delHgTarget.host_group_id}`
            );
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Cannot delete host group." });
              return;
            }
            pushToast("success", "Host Group Deleted", `${delHgTarget.port_id}:${delHgTarget.host_group_id}`);
            setSelectedHgIds([]);
            setSelectedHg(null);
            await qc.invalidateQueries();
            setDelHgTarget(null);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
      />

      {/* Quick Map LUN dialog */}
      <WizardDialog
        open={mapOpen}
        title="Add LUN Path"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setMapOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[460px]"
        finishLabel="Apply"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/hosts/map-lun-batch", {
              mappings: [{
                port_id: mapPort,
                host_group_id: Number(mapHgId),
                ldev_id: Number(mapLdevId),
                lun_id: mapLunId.trim() === "" ? null : Number(mapLunId),
              }],
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "LUN mapping failed." });
              return;
            }
            pushToast("success", "LUN Path Added", `${mapPort}:${mapHgId} → LDEV ${formatLdevSn(Number(mapLdevId))}`);
            await qc.invalidateQueries();
            setMapOpen(false);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "LUN Path",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr>
                    <th className="w-32">Host Group</th>
                    <td>
                      <select className="sn-select w-60 font-mono" value={`${mapPort}:${mapHgId}`} onChange={(e) => { const [p, h] = e.target.value.split(":"); setMapPort(p); setMapHgId(h); }}>
                        {hgRows.map((h) => (
                          <option key={`${h.port_id}:${h.host_group_id}`} value={`${h.port_id}:${h.host_group_id}`}>{h.port_id}:{h.host_group_id} — {h.host_group_name}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                  <tr>
                    <th>LDEV</th>
                    <td>
                      <select className="sn-select w-60 font-mono" value={mapLdevId} onChange={(e) => setMapLdevId(e.target.value)}>
                        {(storage.data?.ldevs ?? []).filter((l) => !l.is_pool_vol).map((l) => (
                          <option key={l.ldev_id} value={l.ldev_id}>{formatLdevSn(l.ldev_id)} — {l.ldev_name}{l.is_external ? " [EXT]" : ""}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                  <tr><th>LUN ID (opt)</th><td><input className="sn-input w-28 font-mono" value={mapLunId} onChange={(e) => setMapLunId(e.target.value)} placeholder="Auto" /></td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Register Initiator WWN */}
      <WizardDialog
        open={initOpen}
        title="Register Initiator WWN"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setInitOpen(false)}
        submitting={submitting}
        error={dialogErr}
        widthClass="max-w-[440px]"
        finishLabel="Register"
        onFinish={async () => {
          setSubmitting(true);
          setDialogErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/hosts/register-initiator", {
              port_id: initPort,
              host_group_id: Number(initHgId),
              initiator_wwn: initWwn,
            });
            if (!res.success) {
              setDialogErr({ status: 400, message: res.error || "Registration failed." });
              return;
            }
            pushToast("success", "WWN Registered", `${initWwn} → ${initPort}:${initHgId}`);
            await qc.invalidateQueries();
            setInitOpen(false);
          } catch (e) {
            setDialogErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "WWN",
            canProceed: Boolean(initWwn.trim()),
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr>
                    <th className="w-32">Host Group</th>
                    <td>
                      <select className="sn-select w-56 font-mono" value={`${initPort}:${initHgId}`} onChange={(e) => { const [p, h] = e.target.value.split(":"); setInitPort(p); setInitHgId(h); }}>
                        {hgRows.map((h) => (
                          <option key={`${h.port_id}:${h.host_group_id}`} value={`${h.port_id}:${h.host_group_id}`}>{h.port_id}:{h.host_group_id} — {h.host_group_name}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                  <tr><th>HBA WWN</th><td><input className="sn-input w-56 font-mono" value={initWwn} onChange={(e) => setInitWwn(e.target.value)} /></td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />
    </div>
  );
}
