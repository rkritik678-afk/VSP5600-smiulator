import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRightLeft,
  BarChart3,
  Cable,
  ChevronDown,
  ChevronRight,
  Cpu,
  Database,
  FileClock,
  FolderOpen,
  HardDrive,
  Layers,
  ListChecks,
  Network,
  PlusSquare,
  Radio,
  Server,
  ShieldAlert,
  Sparkles,
  Terminal,
  Users,
  Workflow,
  Wrench,
  Clock,
  HelpCircle,
} from "lucide-react";
import { useConsole, type NavPageId } from "@/state/console-context";
import { useOverviewQuery, useStorageQuery } from "@/api/queries";
import { traineeApi } from "@/api/client";
import { useQueryClient } from "@tanstack/react-query";
import { toBackendErrorInfo } from "@/state/console-context";

interface TreeNodeProps {
  id: NavPageId;
  label: string;
  icon: typeof Server;
  depth?: number;
  subTab?: string;
  poolId?: number;
  badge?: string | number;
  expandable?: boolean;
  expanded?: boolean;
  onToggleExpand?: () => void;
  accentClass?: string;
}

export function ExplorerSidebar({
  mobileOpen,
  onCloseMobile,
}: {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  const {
    page,
    navigate,
    instructorMode,
    requestQuickAction,
    pushToast,
    recordTask,
    selectedPoolFilter,
  } = useConsole();
  const overview = useOverviewQuery();
  const storage = useStorageQuery();
  const qc = useQueryClient();

  const [sectionOpen, setSectionOpen] = useState<"STORAGE" | "MONITORING" | "SIMULATION" | "ADMIN">("STORAGE");
  const [arrayExpanded, setArrayExpanded] = useState(true);
  const [poolsExpanded, setPoolsExpanded] = useState(true);
  const [replExpanded, setReplExpanded] = useState(true);
  const [loadingLab, setLoadingLab] = useState(false);

  const serial = overview.data?.serial ?? 900001;
  const model = overview.data?.model ?? "VSP 5600";

  const go = (id: NavPageId, opts?: { subTab?: string; poolId?: number }) => {
    navigate(id, opts);
    onCloseMobile();
  };

  const handleLoadPracticeLab = async () => {
    setLoadingLab(true);
    try {
      const res = await traineeApi.post<{
        success: boolean;
        message: string;
        si_pairs_count?: number;
        ti_snapshots_count?: number;
      }>("/api/v1/trainee/load-lab", {});
      recordTask({
        interface: "TRAINEE",
        operation: "Load Practice Lab",
        target: `${model} (S/N:${serial})`,
        status: res.success ? "Completed" : "Failed",
        message: res.message,
      });
      await qc.invalidateQueries();
      pushToast(
        "success",
        "Practice Lab Initialized",
        res.message || "Sample pairs, snapshots, hosts, and LUN mappings loaded."
      );
      go("training");
    } catch (err) {
      const info = toBackendErrorInfo(err);
      recordTask({
        interface: "TRAINEE",
        operation: "Load Practice Lab",
        target: `${model} (S/N:${serial})`,
        status: "Failed",
        message: info.message,
        error: info,
      });
      pushToast("error", "Load Practice Lab Failed", info.message);
    } finally {
      setLoadingLab(false);
    }
  };

  const TreeItem = ({
    id,
    label,
    icon: Icon,
    depth = 0,
    subTab,
    poolId,
    badge,
    expandable,
    expanded,
    onToggleExpand,
    accentClass,
  }: TreeNodeProps) => {
    const active =
      page === id && (poolId === undefined ? selectedPoolFilter === null || id !== "pools" : selectedPoolFilter === poolId);
    return (
      <div
        style={{ paddingLeft: `${8 + depth * 13}px` }}
        className={`flex items-center gap-1 pr-2 h-[22px] text-[11px] cursor-pointer select-none border border-transparent ${
          active
            ? "sn-tree-active"
            : "text-[#e5e8ec] hover:bg-[#46494f]"
        }`}
        onClick={() => go(id, { subTab, poolId })}
      >
        {expandable ? (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onToggleExpand?.();
            }}
            className="grid size-3.5 place-items-center text-[#c9cfd8] hover:text-white cursor-pointer"
            aria-label={expanded ? `Collapse ${label}` : `Expand ${label}`}
          >
            {expanded ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
          </button>
        ) : (
          <span className="inline-block w-3.5 shrink-0" />
        )}
        <Icon className={`size-3.5 shrink-0 ${active ? "text-white" : accentClass || "text-[#d9b85f]"}`} strokeWidth={1.7} />
        <span className="truncate flex-1">{label}</span>
        {badge !== undefined && (
          <span className={`font-mono text-[9px] px-1 rounded-[1px] ${active ? "bg-white/20 text-white" : "text-[#b6bec9]"}`}>
            {badge}
          </span>
        )}
      </div>
    );
  };

  const railContent = (
    <aside className="flex h-full w-[240px] shrink-0 flex-col bg-[#34363a] border-r border-[#1c1e21] text-[#e5e8ec] select-none">
      {/* Explorer Header */}
      <div className="sn-rail-header flex h-7 items-center justify-between px-2.5 border-b border-[#1c1e21]">
        <span className="text-[12px] font-semibold tracking-tight text-white">Explorer</span>
        <span className="font-mono text-[9px] text-[#9eb48c] uppercase">SVOS 9.8.6</span>
      </div>

      {/* Accordion Navigation Sections */}
      <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
        {/* STORAGE SYSTEMS */}
        <button
          type="button"
          onClick={() => setSectionOpen("STORAGE")}
          className={`flex h-6 items-center justify-between px-2.5 text-[11px] font-semibold border-b border-[#222428] cursor-pointer ${
            sectionOpen === "STORAGE"
              ? "bg-[#4a4e54] text-white"
              : "bg-[#3c3f44] text-[#cfd5dd] hover:bg-[#45484e]"
          }`}
        >
          <span>Storage Systems</span>
          {sectionOpen === "STORAGE" ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
        </button>
        {sectionOpen === "STORAGE" && (
          <div className="flex-1 overflow-y-auto sn-scrollbar-dark py-1 bg-[#2e3034] border-b border-[#1c1e21]">
            <TreeItem
              id="overview"
              label={`${model} (S/N:${serial})`}
              icon={Server}
              depth={0}
              expandable
              expanded={arrayExpanded}
              onToggleExpand={() => setArrayExpanded((v) => !v)}
              accentClass="text-[#8cb6f0]"
            />
            {arrayExpanded && (
              <>
                <TreeItem id="tasks" label="Tasks" icon={ListChecks} depth={1} accentClass="text-[#f0c66c]" />
                <TreeItem id="hardware" label="Components" icon={Cpu} depth={1} accentClass="text-[#86ca50]" />
                <TreeItem
                  id="parity-groups"
                  label="Parity Groups"
                  icon={HardDrive}
                  depth={1}
                  badge={storage.data?.parity_groups.length}
                  accentClass="text-[#d9a85a]"
                />
                <TreeItem
                  id="ldevs"
                  label="Logical Devices"
                  icon={Database}
                  depth={1}
                  badge={storage.data?.ldevs.filter((l) => !l.is_pool_vol).length}
                  accentClass="text-[#6cb2eb]"
                />
                <TreeItem
                  id="pools"
                  label="Pools"
                  icon={Layers}
                  depth={1}
                  expandable
                  expanded={poolsExpanded}
                  onToggleExpand={() => setPoolsExpanded((v) => !v)}
                  badge={storage.data?.pools.length}
                  accentClass="text-[#78c5d6]"
                />
                {poolsExpanded &&
                  storage.data?.pools.map((p) => (
                    <TreeItem
                      key={p.pool_id}
                      id="pools"
                      label={`${p.pool_name} (${p.pool_id})`}
                      icon={FolderOpen}
                      depth={2}
                      poolId={p.pool_id}
                      accentClass="text-[#a5d6e1]"
                    />
                  ))}
                <TreeItem
                  id="resource-groups"
                  label="Resource Groups"
                  icon={FolderOpen}
                  depth={1}
                  badge={storage.data?.resource_groups.length}
                  accentClass="text-[#c9b37e]"
                />
                <TreeItem id="san" label="Ports / Host Groups" icon={Cable} depth={1} accentClass="text-[#f0c66c]" />
                <TreeItem id="external-storage" label="External Storage" icon={Network} depth={1} accentClass="text-[#9aa2ae]" />
                <TreeItem id="volume-migration" label="Volume Migration" icon={ArrowRightLeft} depth={1} accentClass="text-[#7ab3f0]" />
                <TreeItem
                  id="local-replication"
                  label="Replication"
                  icon={Workflow}
                  depth={1}
                  expandable
                  expanded={replExpanded}
                  onToggleExpand={() => setReplExpanded((v) => !v)}
                  accentClass="text-[#b8e090]"
                />
                {replExpanded && (
                  <>
                    <TreeItem id="local-replication" label="Local Replication (SI/TI)" icon={Layers} depth={2} accentClass="text-[#93d66b]" />
                    <TreeItem id="remote-replication" label="Remote Replication" icon={Radio} depth={2} accentClass="text-[#7ab3f0]" />
                    <TreeItem id="journals-quorums" label="Journals & Quorums" icon={HardDrive} depth={2} accentClass="text-[#d6a96a]" />
                  </>
                )}
              </>
            )}
          </div>
        )}

        {/* ANALYTICS & MONITORING */}
        <button
          type="button"
          onClick={() => setSectionOpen("MONITORING")}
          className={`flex h-6 items-center justify-between px-2.5 text-[11px] font-semibold border-b border-[#222428] cursor-pointer ${
            sectionOpen === "MONITORING"
              ? "bg-[#4a4e54] text-white"
              : "bg-[#3c3f44] text-[#cfd5dd] hover:bg-[#45484e]"
          }`}
        >
          <span>Analytics &amp; Monitoring</span>
          {sectionOpen === "MONITORING" ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
        </button>
        {sectionOpen === "MONITORING" && (
          <div className="flex-1 overflow-y-auto sn-scrollbar-dark py-1 bg-[#2e3034] border-b border-[#1c1e21]">
            <TreeItem id="monitoring" label="System Health Matrix" icon={Activity} depth={0} accentClass="text-[#86ca50]" />
            <TreeItem
              id="alerts"
              label="Active Alerts"
              icon={AlertTriangle}
              depth={0}
              badge={overview.data?.active_alerts || undefined}
              accentClass="text-[#e89d3c]"
            />
            <TreeItem id="sims" label="SIM / Event Log" icon={FileClock} depth={0} accentClass="text-[#d9b85f]" />
            <TreeItem id="performance" label="Performance & Capacity" icon={BarChart3} depth={0} accentClass="text-[#7ab3f0]" />
          </div>
        )}

        {/* SIMULATION & TRAINING */}
        <button
          type="button"
          onClick={() => setSectionOpen("SIMULATION")}
          className={`flex h-6 items-center justify-between px-2.5 text-[11px] font-semibold border-b border-[#222428] cursor-pointer ${
            sectionOpen === "SIMULATION"
              ? "bg-[#4a4e54] text-white"
              : "bg-[#3c3f44] text-[#cfd5dd] hover:bg-[#45484e]"
          }`}
        >
          <span>Simulation &amp; Training</span>
          {sectionOpen === "SIMULATION" ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
        </button>
        {sectionOpen === "SIMULATION" && (
          <div className="flex-1 overflow-y-auto sn-scrollbar-dark py-1 bg-[#2e3034] border-b border-[#1c1e21]">
            <TreeItem id="snapshots-replay" label="Snapshots & Replay" icon={Clock} depth={0} accentClass="text-[#8cb6f0]" />
            <TreeItem id="training" label="Training Scenarios" icon={ListChecks} depth={0} accentClass="text-[#86ca50]" />
            {instructorMode && (
              <TreeItem
                id="faults"
                label="Fault Injection"
                icon={ShieldAlert}
                depth={0}
                badge="INST"
                accentClass="text-[#f0a545]"
              />
            )}
          </div>
        )}

        {/* ADMINISTRATION */}
        <button
          type="button"
          onClick={() => setSectionOpen("ADMIN")}
          className={`flex h-6 items-center justify-between px-2.5 text-[11px] font-semibold border-b border-[#222428] cursor-pointer ${
            sectionOpen === "ADMIN"
              ? "bg-[#4a4e54] text-white"
              : "bg-[#3c3f44] text-[#cfd5dd] hover:bg-[#45484e]"
          }`}
        >
          <span>Administration</span>
          {sectionOpen === "ADMIN" ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
        </button>
        {sectionOpen === "ADMIN" && (
          <div className="flex-1 overflow-y-auto sn-scrollbar-dark py-1 bg-[#2e3034] border-b border-[#1c1e21]">
            <TreeItem id="cci-terminal" label="CCI Command Terminal" icon={Terminal} depth={0} accentClass="text-[#93d66b]" />
            <TreeItem id="users-audit" label="Users & Audit Log" icon={Users} depth={0} accentClass="text-[#d9b85f]" />
            <TreeItem id="diagnostics" label="API Diagnostics" icon={HelpCircle} depth={0} accentClass="text-[#78c5d6]" />
          </div>
        )}
      </div>

      {/* Bottom pinned General Tasks panel matching ref_01, ref_03, ref_07, ref_09, ref_10 */}
      <div className="shrink-0 border-t-2 border-[#6db33f] bg-[#2a2c30]">
        <div className="sn-rail-header flex h-6 items-center px-2.5 border-b border-[#1b1d20]">
          <span className="text-[11px] font-semibold text-white">General Tasks</span>
        </div>
        <div className="py-1 text-[11px] max-h-[196px] overflow-y-auto sn-scrollbar-dark">
          {[
            { label: "Create Parity Group", icon: HardDrive, action: () => { go("parity-groups"); requestQuickAction("create-pg"); } },
            { label: "Create Pools", icon: Layers, action: () => { go("pools"); requestQuickAction("create-pool"); } },
            { label: "Create LDEVs", icon: PlusSquare, action: () => { go("ldevs"); requestQuickAction("create-ldev"); } },
            { label: "Create Host Groups / LUN", icon: Cable, action: () => { go("san", { subTab: "HOST_GROUPS" }); requestQuickAction("create-hg"); } },
            { label: "Add External Volumes", icon: Network, action: () => { go("external-storage"); requestQuickAction("uvm-map"); } },
            { label: "Volume Migration", icon: ArrowRightLeft, action: () => go("volume-migration") },
            { label: "Create SI Pairs", icon: Workflow, action: () => { go("local-replication", { subTab: "SI" }); requestQuickAction("create-si"); } },
            { label: "Create TI Snapshots", icon: Wrench, action: () => { go("local-replication", { subTab: "TI" }); requestQuickAction("create-ti"); } },
            { label: "Create Remote Pairs", icon: Radio, action: () => { go("remote-replication", { subTab: "TC" }); requestQuickAction("create-remote"); } },
            { label: "Open CCI Terminal", icon: Terminal, action: () => go("cci-terminal") },
          ].map((task) => {
            const Icon = task.icon;
            return (
              <button
                key={task.label}
                type="button"
                onClick={task.action}
                className="flex w-full items-center gap-2 px-3 py-1 text-left text-[#dfe3e8] hover:bg-[#3f444c] cursor-pointer"
              >
                <Icon className="size-3.5 text-[#87b5ee] shrink-0" strokeWidth={1.7} />
                <span className="truncate">{task.label}</span>
              </button>
            );
          })}
          <button
            type="button"
            disabled={loadingLab}
            onClick={() => void handleLoadPracticeLab()}
            className="flex w-full items-center gap-2 px-3 py-1 text-left text-[#cbe8a8] hover:bg-[#3b4731] cursor-pointer disabled:opacity-50 border-t border-[#3b3e44] mt-0.5 pt-1.5"
          >
            <Sparkles className="size-3.5 text-[#86ca50] shrink-0" />
            <span className="truncate">{loadingLab ? "Loading Lab..." : "Load Practice Lab"}</span>
          </button>
        </div>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden lg:flex h-full">{railContent}</div>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="h-full shadow-2xl">{railContent}</div>
          <div className="flex-1 bg-black/45" onClick={onCloseMobile} />
        </div>
      )}
    </>
  );
}
