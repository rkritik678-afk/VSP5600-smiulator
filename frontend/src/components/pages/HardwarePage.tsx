import { useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Cpu, HardDrive, Server, Wind, Wrench, Zap } from "lucide-react";
import { useHardwareQuery, useOverviewQuery } from "@/api/queries";
import { traineeApi } from "@/api/client";
import type { HardwareComponent } from "@/api/types";
import { formatBytesCompact, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";
import { ConfirmDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

export function HardwarePage() {
  const qc = useQueryClient();
  const { recordTask, pushToast } = useConsole();
  const overview = useOverviewQuery();
  const hw = useHardwareQuery();

  const [tab, setTab] = useState<"CHASSIS" | "INVENTORY">("CHASSIS");
  const [selected, setSelected] = useState<HardwareComponent | null>(null);
  const [pendingFru, setPendingFru] = useState<{ comp: HardwareComponent; action: "REMOVE" | "INSERT" } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [fruError, setFruError] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  const drivesByBox = useMemo(() => {
    const map: Record<string, HardwareComponent[]> = {};
    for (const c of hw.data?.components ?? []) {
      if (c.component_type === "DRIVE") {
        const key = c.parent_id ?? "UNKNOWN";
        if (!map[key]) map[key] = [];
        map[key].push(c);
      }
    }
    Object.values(map).forEach((arr) =>
      arr.sort((a, b) => (a.slot_id ?? "").localeCompare(b.slot_id ?? "", undefined, { numeric: true }))
    );
    return map;
  }, [hw.data]);

  const handleFruConfirm = async () => {
    if (!pendingFru) return;
    setSubmitting(true);
    setFruError(null);
    try {
      const res = await traineeApi.post<{ success: boolean; status?: string; error?: string }>(
        "/api/v1/trainee/hardware/fru",
        { component_id: pendingFru.comp.component_id, action: pendingFru.action }
      );
      if (!res.success) {
        setFruError({ status: 400, message: res.error || "FRU action rejected by backend." });
        return;
      }
      recordTask({
        interface: "TRAINEE",
        operation: `FRU_${pendingFru.action}`,
        target: pendingFru.comp.component_id,
        status: "Completed",
        message: `Component status is now ${res.status ?? "updated"}.`,
      });
      pushToast("success", `FRU ${pendingFru.action}`, `${pendingFru.comp.component_id} → ${res.status}`);
      await qc.invalidateQueries();
      setSelected((prev) =>
        prev && prev.component_id === pendingFru.comp.component_id
          ? {
              ...prev,
              status: res.status ?? prev.status,
              led_state: res.status === "NORMAL" ? "GREEN" : "AMBER",
            }
          : prev
      );
      setPendingFru(null);
    } catch (err) {
      const info = toBackendErrorInfo(err);
      setFruError(info);
      recordTask({
        interface: "TRAINEE",
        operation: `FRU_${pendingFru.action}`,
        target: pendingFru.comp.component_id,
        status: "Failed",
        message: info.message,
        error: info,
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (hw.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Components" breadcrumbs={["VSP 5600", "Components"]} />
        <StateMessage kind="loading" message="Loading hardware inventory from backend..." />
      </div>
    );
  }

  if (hw.isError || !hw.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Components" breadcrumbs={["VSP 5600", "Components"]} onRefresh={() => void hw.refetch()} />
        <StateMessage kind="error" onRetry={() => void hw.refetch()} />
      </div>
    );
  }

  const components = hw.data.components;
  const drives = components.filter((c) => c.component_type === "DRIVE");
  const failedCount = components.filter((c) => c.status !== "NORMAL").length;

  const invColumns: GridColumn<HardwareComponent>[] = [
    {
      key: "component_id",
      header: "Component ID",
      sortable: true,
      render: (r) => (
        <button type="button" className="sn-link font-mono font-semibold" onClick={() => setSelected(r)}>
          {r.component_id}
        </button>
      ),
    },
    { key: "component_type", header: "Type", sortable: true, render: (r) => <span className="font-mono">{r.component_type}</span> },
    { key: "chassis_id", header: "Chassis", sortable: true, render: (r) => <span className="font-mono">CH-{r.chassis_id}</span> },
    { key: "slot_id", header: "Slot", sortable: true, render: (r) => <span className="font-mono">{r.slot_id ?? "—"}</span> },
    { key: "status", header: "Status", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    {
      key: "led_state",
      header: "LED",
      render: (r) => (
        <span className="inline-flex items-center gap-1.5 font-mono text-[10px]">
          <span
            className={`size-2 rounded-full border ${
              r.led_state === "GREEN"
                ? "bg-[#49a338] border-[#29631d]"
                : r.led_state === "AMBER"
                  ? "bg-[#e58e1a] border-[#995705]"
                  : "bg-[#9aa2ae] border-[#5f6670]"
            }`}
          />
          {r.led_state}
        </span>
      ),
    },
    {
      key: "family",
      header: "Media / Details",
      render: (r) =>
        r.details?.family ? (
          <span className="font-mono text-[10px]">
            {r.details.family} · {formatBytesCompact(r.details.capacity_bytes)}
            {r.details.parity_group_id ? ` · PG ${r.details.parity_group_id}` : ""}
          </span>
        ) : (
          <span className="text-[#8d949e]">—</span>
        ),
    },
    { key: "is_fru", header: "FRU", render: (r) => <span className="font-mono">{r.is_fru ? "Yes" : "No"}</span> },
  ];

  const activeComp = selected ?? components.find((c) => c.component_type === "CONTROLLER_NODE") ?? null;

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Components (Hardware Topology)"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Components"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void hw.refetch()}
        refreshing={hw.isFetching}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-36">Chassis</th>
              <td className="font-mono w-28">{hw.data.chassis_count}</td>
              <th className="w-40">Controller Nodes</th>
              <td className="font-mono w-28">{hw.data.nodes.length}</td>
              <th className="w-40">Drive Enclosures</th>
              <td className="font-mono w-28">{hw.data.drive_boxes.length}</td>
              <th className="w-40">Physical Drives</th>
              <td className="font-mono w-28">{drives.length}</td>
              <th className="w-36">Non-Normal FRUs</th>
              <td className={`font-mono font-semibold ${failedCount > 0 ? "text-[#a81c1c]" : "text-[#2d6e35]"}`}>
                {failedCount}
              </td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <FolderTabs
        activeId={tab}
        onChange={(id) => setTab(id as "CHASSIS" | "INVENTORY")}
        tabs={[
          { id: "CHASSIS", label: "Rack & Chassis View" },
          { id: "INVENTORY", label: "Hardware Inventory", count: components.length },
        ]}
      />

      <div className="flex-1 min-h-0 flex flex-col xl:flex-row gap-2 p-2 overflow-hidden">
        {/* Main Hardware Pane */}
        <div className="flex-1 min-h-0 overflow-y-auto sn-scrollbar flex flex-col gap-2.5">
          {tab === "CHASSIS" ? (
            <>
              {/* Realistic Rack Enclosure Chassis — Controller Nodes */}
              <div className="border border-[#3a3e44] bg-[#2a2d32] p-3 text-white shadow-sm">
                <div className="flex items-center justify-between border-b border-[#454952] pb-2 mb-3">
                  <div className="flex items-center gap-2">
                    <Server className="size-4 text-[#86ca50]" />
                    <span className="font-semibold text-[12px]">
                      VSP 5600 Controller Chassis (DKC) — Front / Rear Logical View
                    </span>
                  </div>
                  <span className="font-mono text-[10px] text-[#aeb6c2]">
                    Click any module or drive bay to inspect properties / FRU actions
                  </span>
                </div>

                {/* Controller Node Blades */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                  {hw.data.nodes.map((node) => {
                    const comp = components.find((c) => c.component_id === `NODE-${node.node_id}`);
                    const isSel = activeComp?.component_id === comp?.component_id;
                    const ok = node.status === "NORMAL";
                    return (
                      <button
                        key={node.node_id}
                        type="button"
                        onClick={() => comp && setSelected(comp)}
                        className={`text-left border p-2.5 transition-colors cursor-pointer ${
                          isSel
                            ? "border-[#5ca0ff] bg-[#313e52]"
                            : ok
                              ? "border-[#555a63] bg-[#363a40] hover:border-[#86ca50]"
                              : "border-[#d14747] bg-[#452c2c]"
                        }`}
                      >
                        <div className="flex items-center justify-between mb-2">
                          <div className="flex items-center gap-2">
                            <span
                              className={`size-2.5 rounded-full border ${
                                ok ? "bg-[#5cd145] border-[#2d701e]" : "bg-[#e58e1a] border-[#8c5206]"
                              }`}
                            />
                            <span className="font-mono text-[12px] font-bold">NODE-{node.node_id}</span>
                          </div>
                          <StatusPill status={node.status} />
                        </div>

                        {/* Front bezel metallic visual slots */}
                        <div className="grid grid-cols-4 gap-1.5 mb-2">
                          <div className="border border-[#5c626d] bg-[#222529] px-1.5 py-1.5 text-center font-mono text-[9px] text-[#cfd5dd]">
                            MPB-0
                          </div>
                          <div className="border border-[#5c626d] bg-[#222529] px-1.5 py-1.5 text-center font-mono text-[9px] text-[#cfd5dd]">
                            MPB-1
                          </div>
                          <div className="border border-[#5c626d] bg-[#222529] px-1.5 py-1.5 text-center font-mono text-[9px] text-[#98c8ff]">
                            CM-CACHE
                          </div>
                          <div className="border border-[#5c626d] bg-[#222529] px-1.5 py-1.5 text-center font-mono text-[9px] text-[#b5df96]">
                            CHB-FC
                          </div>
                        </div>

                        <div className="flex items-center gap-4 text-[10px] font-mono text-[#c5cbd4]">
                          <span className="inline-flex items-center gap-1">
                            <Zap className="size-3 text-[#d9b85f]" /> PSU: {node.psu_count}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <Wind className="size-3 text-[#7ab3f0]" /> Fans: {node.fan_count}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Drive Enclosures (DBOX) with real clickable drive bays */}
              {hw.data.drive_boxes.map((box) => {
                const boxDrives = drivesByBox[box.box_id] ?? [];
                const slotsTotal = Math.max(box.slot_count, boxDrives.length);
                return (
                  <div key={box.box_id} className="border border-[#3a3e44] bg-[#2b2e33] p-3 text-white">
                    <div className="flex items-center justify-between border-b border-[#454952] pb-2 mb-2.5">
                      <div className="flex items-center gap-2">
                        <HardDrive className="size-4 text-[#d9b85f]" />
                        <span className="font-mono text-[12px] font-semibold">
                          Drive Enclosure: {box.box_id}
                        </span>
                        <span className="font-mono text-[10px] text-[#b6bec9]">
                          ({boxDrives.length} / {slotsTotal} bays populated)
                        </span>
                      </div>
                      <StatusPill status={box.status} />
                    </div>

                    <div className="grid grid-cols-6 sm:grid-cols-8 md:grid-cols-12 gap-1.5 bg-[#1b1d20] p-2 border border-[#444850]">
                      {Array.from({ length: slotsTotal }).map((_, idx) => {
                        const slotLabel = `SLOT-${idx}`;
                        const drive =
                          boxDrives.find((d) => d.slot_id === slotLabel) ??
                          boxDrives.find((d) => d.slot_id === `SLOT-${idx + 1}`) ??
                          boxDrives[idx];
                        if (!drive) {
                          return (
                            <div
                              key={idx}
                              className="h-14 border border-dashed border-[#494e57] bg-[#23262a] flex flex-col items-center justify-center text-[9px] font-mono text-[#69707a]"
                              title={`Bay ${idx}: Empty`}
                            >
                              <span>{String(idx).padStart(2, "0")}</span>
                              <span className="text-[8px]">EMPTY</span>
                            </div>
                          );
                        }
                        const isSel = activeComp?.component_id === drive.component_id;
                        const ok = drive.status === "NORMAL";
                        return (
                          <button
                            key={drive.component_id}
                            type="button"
                            onClick={() => setSelected(drive)}
                            title={`${drive.component_id} (${drive.details?.family ?? "DRIVE"}) — ${drive.status}`}
                            className={`h-14 border p-1 flex flex-col justify-between text-left transition-colors cursor-pointer ${
                              isSel
                                ? "border-[#5ca0ff] bg-[#294061]"
                                : ok
                                  ? "border-[#585d66] bg-[#363a40] hover:border-[#86ca50]"
                                  : "border-[#d63e3e] bg-[#4f2626]"
                            }`}
                          >
                            <div className="flex items-center justify-between w-full">
                              <span
                                className={`size-2 rounded-full border ${
                                  ok ? "bg-[#5cd145] border-[#29631d]" : "bg-[#e58e1a] border-[#8c5206]"
                                }`}
                              />
                              <span className="font-mono text-[8px] text-[#cfd5dd]">
                                {String(idx).padStart(2, "0")}
                              </span>
                            </div>
                            <div className="w-full h-1 bg-[#1e2024] border border-[#4f545d]" />
                            <div className="font-mono text-[7px] leading-tight text-[#d5dbe3] truncate">
                              {drive.details?.family?.replace("_SSD", "") ?? "DRV"}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </>
          ) : (
            <DataGrid
              data={components}
              columns={invColumns}
              getRowId={(r) => r.component_id}
              onRowClick={(r) => setSelected(r)}
              activeRowId={activeComp?.component_id ?? null}
              filterText={(r) => `${r.component_id} ${r.component_type} ${r.status} ${r.slot_id ?? ""} ${r.details?.family ?? ""}`}
              pageSize={30}
            />
          )}
        </div>

        {/* Right Property Inspector & FRU Maintenance Drawer */}
        <aside className="w-full xl:w-[310px] shrink-0 border border-[#b9bec5] bg-white flex flex-col">
          <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white">
            <span className="text-[11px] font-semibold flex items-center gap-1.5">
              <Cpu className="size-3" /> Component Properties
            </span>
          </div>
          {!activeComp ? (
            <div className="p-6 text-center text-[11px] text-[#8d949e]">
              Select a component from the chassis or table to inspect details.
            </div>
          ) : (
            <div className="p-3 space-y-3 overflow-y-auto sn-scrollbar flex-1">
              <div className="flex items-start justify-between border-b border-[#dcdfe4] pb-2">
                <div>
                  <div className="font-mono text-[10px] uppercase text-[#5b626c]">{activeComp.component_type}</div>
                  <div className="font-mono text-[13px] font-bold text-[#1e2024]">{activeComp.component_id}</div>
                </div>
                <StatusPill status={activeComp.status} />
              </div>

              <table className="sn-summary-table">
                <tbody>
                  <tr><th className="w-28">Chassis</th><td className="font-mono">Chassis #{activeComp.chassis_id}</td></tr>
                  <tr><th>Parent</th><td className="font-mono">{activeComp.parent_id ?? "Root"}</td></tr>
                  <tr><th>Slot</th><td className="font-mono">{activeComp.slot_id ?? "Direct"}</td></tr>
                  <tr><th>LED State</th><td className="font-mono">{activeComp.led_state}</td></tr>
                  <tr><th>FRU Replaceable</th><td className="font-mono">{activeComp.is_fru ? "Yes" : "No"}</td></tr>
                  {activeComp.details?.family && (
                    <tr><th>Drive Family</th><td className="font-mono">{activeComp.details.family}</td></tr>
                  )}
                  {activeComp.details?.capacity_bytes !== undefined && (
                    <tr><th>Raw Capacity</th><td className="font-mono">{formatBytesCompact(activeComp.details.capacity_bytes)}</td></tr>
                  )}
                  {activeComp.details?.parity_group_id !== undefined && (
                    <tr><th>Parity Group</th><td className="font-mono">{activeComp.details.parity_group_id ?? "Spare / Unassigned"}</td></tr>
                  )}
                </tbody>
              </table>

              {activeComp.is_fru && (
                <div className="border-t border-[#dcdfe4] pt-3 space-y-2">
                  <div className="text-[11px] font-semibold text-[#2d3238] flex items-center gap-1.5">
                    <Wrench className="size-3.5 text-[#8f6b32]" /> FRU Maintenance Actions
                  </div>
                  <p className="text-[10px] text-[#5b626c] leading-relaxed">
                    Executes <code>POST /api/v1/trainee/hardware/fru</code> directly against the simulator hardware state.
                  </p>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      className="sn-btn sn-btn-danger flex-1"
                      onClick={() => {
                        setFruError(null);
                        setPendingFru({ comp: activeComp, action: "REMOVE" });
                      }}
                    >
                      Remove FRU
                    </button>
                    <button
                      type="button"
                      className="sn-btn sn-btn-primary flex-1"
                      onClick={() => {
                        setFruError(null);
                        setPendingFru({ comp: activeComp, action: "INSERT" });
                      }}
                    >
                      Insert / Replace
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </aside>
      </div>

      <ConfirmDialog
        open={Boolean(pendingFru)}
        title={pendingFru?.action === "REMOVE" ? "Confirm FRU Removal" : "Confirm FRU Insertion / Replacement"}
        description={
          pendingFru?.action === "REMOVE"
            ? "Removing this Field Replaceable Unit marks it FAILED in the canonical hardware topology and updates subsystem health."
            : "Inserting or replacing this FRU restores its status to NORMAL in the canonical hardware topology."
        }
        targetLabel={pendingFru?.comp.component_id}
        confirmLabel={pendingFru?.action === "REMOVE" ? "Remove FRU" : "Insert FRU"}
        danger={pendingFru?.action === "REMOVE"}
        submitting={submitting}
        error={fruError}
        onConfirm={() => void handleFruConfirm()}
        onCancel={() => {
          setPendingFru(null);
          setFruError(null);
        }}
      />
    </div>
  );
}
