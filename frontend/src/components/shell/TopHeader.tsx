import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Bell,
  FileText,
  Lock,
  Unlock,
  ChevronRight,
  Shield,
  GraduationCap,
} from "lucide-react";
import { useConsole } from "@/state/console-context";
import { useOverviewQuery, useAlertsQuery, useClockQuery } from "@/api/queries";
import { formatSimTime, classifyStatus } from "@/lib/format";

interface MenuItem {
  label: string;
  onClick?: () => void;
  disabled?: boolean;
  divider?: boolean;
  children?: MenuItem[];
}

export function TopHeader({ onToggleMobileNav }: { onToggleMobileNav: () => void }) {
  const {
    navigate,
    goBack,
    goForward,
    canGoBack,
    canGoForward,
    instructorMode,
    setInstructorMode,
    operationLocked,
    setOperationLocked,
    requestQuickAction,
    setHelpOpen,
  } = useConsole();

  const overview = useOverviewQuery();
  const alerts = useAlertsQuery();
  const clock = useClockQuery();
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const [openSub, setOpenSub] = useState<string | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
        setOpenSub(null);
      }
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const alertCount = alerts.data?.length ?? overview.data?.active_alerts ?? 0;
  const overallTone = classifyStatus(overview.data?.overall_status ?? "UNKNOWN");

  const closeMenus = () => {
    setOpenMenu(null);
    setOpenSub(null);
  };

  const menus: Record<string, MenuItem[]> = {
    File: [
      { label: "System Overview", onClick: () => { navigate("overview"); closeMenus(); } },
      { label: "Tasks / Operation History", onClick: () => { navigate("tasks"); closeMenus(); } },
      { label: "", divider: true },
      { label: "API / Connection Diagnostics", onClick: () => { navigate("diagnostics"); closeMenus(); } },
    ],
    Maintenance: [
      { label: "Components / FRU Maintenance", onClick: () => { navigate("hardware"); closeMenus(); } },
      { label: "System Alerts", onClick: () => { navigate("alerts"); closeMenus(); } },
      { label: "SIM Event Log", onClick: () => { navigate("sims"); closeMenus(); } },
      { label: "", divider: true },
      { label: "Snapshots & State Replay", onClick: () => { navigate("snapshots-replay"); closeMenus(); } },
      ...(instructorMode
        ? [{ label: "Fault Injection Console", onClick: () => { navigate("faults"); closeMenus(); } }]
        : []),
    ],
    Actions: [
      {
        label: "Component",
        children: [
          { label: "View Hardware Chassis & Drives", onClick: () => { navigate("hardware"); closeMenus(); } },
          { label: "View Port Condition", onClick: () => { navigate("san", { subTab: "PORTS" }); closeMenus(); } },
        ],
      },
      {
        label: "Logical Device",
        children: [
          { label: "View LDEVs", onClick: () => { navigate("ldevs"); closeMenus(); } },
          { label: "Create LDEV...", onClick: () => { navigate("ldevs"); requestQuickAction("create-ldev"); closeMenus(); } },
        ],
      },
      {
        label: "Port / Host Group",
        children: [
          { label: "View Ports & Host Groups", onClick: () => { navigate("san"); closeMenus(); } },
          { label: "Create Host Groups...", onClick: () => { navigate("san", { subTab: "HOST_GROUPS" }); requestQuickAction("create-hg"); closeMenus(); } },
          { label: "Map LUN Path...", onClick: () => { navigate("san", { subTab: "HOST_GROUPS" }); requestQuickAction("map-lun"); closeMenus(); } },
          { label: "Brocade FOS CLI (Open CCI Terminal)", onClick: () => { navigate("cci-terminal"); closeMenus(); } },
        ],
      },
      {
        label: "Pool",
        children: [
          { label: "View Pools", onClick: () => { navigate("pools"); closeMenus(); } },
          { label: "Create Dynamic Pool...", onClick: () => { navigate("pools"); requestQuickAction("create-pool"); closeMenus(); } },
        ],
      },
      {
        label: "Parity Group",
        children: [
          { label: "View Parity Groups", onClick: () => { navigate("parity-groups"); closeMenus(); } },
          { label: "Create Parity Group...", onClick: () => { navigate("parity-groups"); requestQuickAction("create-pg"); closeMenus(); } },
        ],
      },
      {
        label: "External Storage (UVM)",
        children: [
          { label: "View External Storages", onClick: () => { navigate("external-storage"); closeMenus(); } },
          { label: "Add External Volumes...", onClick: () => { navigate("external-storage"); requestQuickAction("uvm-map"); closeMenus(); } },
          { label: "Volume Migration...", onClick: () => { navigate("volume-migration"); closeMenus(); } },
        ],
      },
      {
        label: "Local Replication",
        children: [
          { label: "ShadowImage (SI) Pairs", onClick: () => { navigate("local-replication", { subTab: "SI" }); closeMenus(); } },
          { label: "Thin Image (TI) Snapshots", onClick: () => { navigate("local-replication", { subTab: "TI" }); closeMenus(); } },
          { label: "Create SI Pair...", onClick: () => { navigate("local-replication", { subTab: "SI" }); requestQuickAction("create-si"); closeMenus(); } },
        ],
      },
      {
        label: "Remote Replication",
        children: [
          { label: "TrueCopy (TC) Pairs", onClick: () => { navigate("remote-replication", { subTab: "TC" }); closeMenus(); } },
          { label: "Universal Replicator (UR)", onClick: () => { navigate("remote-replication", { subTab: "UR" }); closeMenus(); } },
          { label: "Global-Active Device (GAD)", onClick: () => { navigate("remote-replication", { subTab: "GAD" }); closeMenus(); } },
          { label: "Journals & Quorums", onClick: () => { navigate("journals-quorums"); closeMenus(); } },
        ],
      },
      { label: "", divider: true },
      { label: "View Resource Groups / VSM", onClick: () => { navigate("resource-groups"); closeMenus(); } },
    ],
    Reports: [
      { label: "System Health Report", onClick: () => { navigate("monitoring"); closeMenus(); } },
      { label: "Capacity & Utilization", onClick: () => { navigate("performance"); closeMenus(); } },
      { label: "Audit Log Report", onClick: () => { navigate("users-audit"); closeMenus(); } },
    ],
    Tools: [
      { label: "CCI Command Terminal (HORCM)", onClick: () => { navigate("cci-terminal"); closeMenus(); } },
      { label: "Training Scenarios", onClick: () => { navigate("training"); closeMenus(); } },
      { label: "Users & Access Control", onClick: () => { navigate("users-audit"); closeMenus(); } },
    ],
    Help: [
      { label: "VSP 5600 Simulator Guide", onClick: () => { setHelpOpen(true); closeMenus(); } },
      { label: "API Diagnostics", onClick: () => { navigate("diagnostics"); closeMenus(); } },
    ],
  };

  return (
    <header className="shrink-0 select-none z-40">
      {/* Row 1: Brand strip matching Hitachi Device Manager Storage Navigator */}
      <div className="sn-header-top flex h-[28px] items-center justify-between px-3 text-white border-b border-[#181a1c]">
        <div className="flex items-center gap-2.5 min-w-0">
          <button
            type="button"
            onClick={onToggleMobileNav}
            className="lg:hidden sn-btn-header h-[20px] px-1.5 text-[10px]"
            aria-label="Toggle Explorer sidebar"
          >
            ☰
          </button>
          <button
            type="button"
            onClick={() => navigate("overview")}
            className="flex items-baseline gap-2 bg-transparent border-0 text-white cursor-pointer p-0 truncate"
          >
            <span className="text-[14px] font-semibold tracking-tight">Hitachi Device Manager</span>
            <span className="text-[11px] font-normal text-[#c8cdd4]">Storage Navigator</span>
            <span className="hidden sm:inline-flex items-center rounded-[2px] border border-[#6db33f]/50 bg-[#6db33f]/15 px-1.5 py-0 font-mono text-[9px] font-semibold text-[#a5de7f] uppercase tracking-wider">
              VSP 5600 Simulator
            </span>
          </button>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          {overview.data && (
            <span className="hidden md:inline font-mono text-[10px] text-[#bfc6cf]">
              {overview.data.model} (S/N:{overview.data.serial})
            </span>
          )}
          <span className="font-bold tracking-[0.18em] text-[12px] text-[#e5e8ec]">
            HITACHI
          </span>
        </div>
      </div>

      {/* Row 2: Menu bar + Utility buttons */}
      <div
        ref={menuRef}
        className="sn-header-menu flex h-[27px] items-center justify-between px-2 text-[#e6e9ed] border-b border-[#141518] relative"
      >
        {/* Left: Back/Forward + Desktop Menus */}
        <div className="flex items-center gap-0.5 min-w-0 overflow-visible">
          <button
            type="button"
            onClick={goBack}
            disabled={!canGoBack}
            className="grid size-[20px] place-items-center rounded-[2px] border border-[#4d5159] bg-[#36393f] text-[#e5e8ec] hover:bg-[#494d55] disabled:opacity-35 cursor-pointer"
            title="Back"
          >
            <ArrowLeft className="size-3" />
          </button>
          <button
            type="button"
            onClick={goForward}
            disabled={!canGoForward}
            className="grid size-[20px] place-items-center rounded-[2px] border border-[#4d5159] bg-[#36393f] text-[#e5e8ec] hover:bg-[#494d55] disabled:opacity-35 cursor-pointer mr-1.5"
            title="Forward"
          >
            <ArrowRight className="size-3" />
          </button>

          <nav className="hidden md:flex items-center gap-0.5" aria-label="Console Menu">
            {Object.entries(menus).map(([menuName, items]) => {
              const isOpen = openMenu === menuName;
              return (
                <div key={menuName} className="relative">
                  <button
                    type="button"
                    onClick={() => {
                      setOpenMenu(isOpen ? null : menuName);
                      setOpenSub(null);
                    }}
                    className={`h-[21px] px-2.5 text-[11px] rounded-[2px] cursor-pointer ${
                      isOpen
                        ? "bg-gradient-to-b from-[#3b7ad6] to-[#1d54a4] text-white"
                        : "text-[#e4e7eb] hover:bg-[#43474f]"
                    }`}
                  >
                    {menuName}
                  </button>
                  {isOpen && (
                    <div className="absolute left-0 top-[22px] z-50 min-w-[205px] border border-[#7c838d] bg-[#e9ecef] py-0.5 text-[#1e2024] shadow-xl">
                      {items.map((item, idx) => {
                        if (item.divider) {
                          return <div key={`d-${idx}`} className="my-0.5 border-t border-[#c4c8ce]" />;
                        }
                        if (item.children) {
                          const subOpen = openSub === item.label;
                          return (
                            <div
                              key={item.label}
                              className="relative"
                              onMouseEnter={() => setOpenSub(item.label)}
                              onMouseLeave={() => setOpenSub(null)}
                            >
                              <button
                                type="button"
                                className={`flex w-full items-center justify-between px-3 py-1 text-left text-[11px] cursor-pointer ${
                                  subOpen ? "bg-[#9ec2f3] text-[#0e2a54]" : "hover:bg-[#9ec2f3]"
                                }`}
                              >
                                <span>{item.label}</span>
                                <ChevronRight className="size-3" />
                              </button>
                              {subOpen && (
                                <div className="absolute left-full top-[-2px] min-w-[215px] border border-[#7c838d] bg-[#e9ecef] py-0.5 shadow-xl">
                                  {item.children.map((sub) => (
                                    <button
                                      key={sub.label}
                                      type="button"
                                      onClick={sub.onClick}
                                      className="block w-full px-3 py-1 text-left text-[11px] hover:bg-[#9ec2f3] hover:text-[#0e2a54] cursor-pointer"
                                    >
                                      {sub.label}
                                    </button>
                                  ))}
                                </div>
                              )}
                            </div>
                          );
                        }
                        return (
                          <button
                            key={item.label}
                            type="button"
                            disabled={item.disabled}
                            onClick={item.onClick}
                            className="block w-full px-3 py-1 text-left text-[11px] hover:bg-[#9ec2f3] hover:text-[#0e2a54] disabled:opacity-45 cursor-pointer"
                          >
                            {item.label}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>
        </div>

        {/* Right: Utility buttons matching ref_01, ref_02, ref_03, ref_07, ref_09 */}
        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={() => navigate("alerts")}
            className="sn-btn-header"
            title="View active alerts"
          >
            <span
              className={`inline-block size-2 rounded-full border ${
                alertCount > 0 || overallTone === "critical"
                  ? "bg-[#e03838] border-[#941515]"
                  : overallTone === "warning"
                    ? "bg-[#e58e1a] border-[#a86208]"
                    : "bg-[#56bf41] border-[#317c22]"
              }`}
            />
            <Bell className="size-3" />
            <span>Alert{alertCount > 0 ? ` (${alertCount})` : ""}</span>
          </button>

          <button
            type="button"
            onClick={() => navigate("users-audit")}
            className="sn-btn-header hidden sm:inline-flex"
            title="View audit log"
          >
            <FileText className="size-3" />
            <span>Audit Log</span>
          </button>

          <button
            type="button"
            onClick={() => setOperationLocked(!operationLocked)}
            className={`sn-btn-header hidden xl:inline-flex ${
              operationLocked ? "!border-[#d99b38] !text-[#ffd894]" : ""
            }`}
            title="Simulated operation lock indicator"
          >
            {operationLocked ? <Lock className="size-3" /> : <Unlock className="size-3" />}
            <span>{operationLocked ? "Operation Locked" : "Operation Unlocked"}</span>
          </button>

          <button
            type="button"
            onClick={() => setInstructorMode(!instructorMode)}
            className={`sn-btn-header ${
              instructorMode
                ? "!bg-gradient-to-b !from-[#b87c24] !to-[#8c5a13] !border-[#5f3a07] !text-white font-semibold"
                : ""
            }`}
            title="Toggle between Trainee View and Instructor Mode (unlocks Fault Injection)"
          >
            {instructorMode ? <Shield className="size-3" /> : <GraduationCap className="size-3" />}
            <span>{instructorMode ? "Instructor" : "Trainee"}</span>
          </button>

          {clock.data && (
            <span className="hidden lg:inline-flex items-center px-1.5 font-mono text-[10px] text-[#b9e29c] border-l border-[#494d54] ml-0.5">
              {formatSimTime(clock.data.current_time)}
            </span>
          )}
        </div>
      </div>

      {/* Signature Hitachi Green Rule matching rkdesign references */}
      <div className="sn-green-rule" />
    </header>
  );
}
