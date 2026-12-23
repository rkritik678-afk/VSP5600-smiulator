import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { X, CheckCircle2, AlertTriangle, Info } from "lucide-react";
import { eventRouter } from "@/api/events";
import { useConsole } from "@/state/console-context";
import { TopHeader } from "@/components/shell/TopHeader";
import { ExplorerSidebar } from "@/components/shell/ExplorerSidebar";
import { StatusBar } from "@/components/shell/StatusBar";
import { HelpDialog } from "@/components/shell/HelpDialog";

import { OverviewPage } from "@/components/pages/OverviewPage";
import { TasksPage } from "@/components/pages/TasksPage";
import { HardwarePage } from "@/components/pages/HardwarePage";
import { LdevsPage } from "@/components/pages/LdevsPage";
import { PoolsPage } from "@/components/pages/PoolsPage";
import { ParityGroupsPage } from "@/components/pages/ParityGroupsPage";
import { ResourceGroupsPage } from "@/components/pages/ResourceGroupsPage";
import { ExternalStoragePage } from "@/components/pages/ExternalStoragePage";
import { VolumeMigrationPage } from "@/components/pages/VolumeMigrationPage";
import { SanPage } from "@/components/pages/SanPage";
import { LocalReplicationPage } from "@/components/pages/LocalReplicationPage";
import { RemoteReplicationPage } from "@/components/pages/RemoteReplicationPage";
import { MonitoringPage } from "@/components/pages/MonitoringPage";
import { SnapshotsReplayPage } from "@/components/pages/SnapshotsReplayPage";
import { FaultsPage } from "@/components/pages/FaultsPage";
import { TrainingPage } from "@/components/pages/TrainingPage";
import { CciTerminalPage } from "@/components/pages/CciTerminalPage";
import { UsersAuditPage } from "@/components/pages/UsersAuditPage";
import { DiagnosticsPage } from "@/components/pages/DiagnosticsPage";

function ToastRack() {
  const { toasts, dismissToast } = useConsole();
  if (toasts.length === 0) return null;
  return (
    <div className="fixed bottom-8 right-3 z-50 flex flex-col gap-1.5 w-[320px] max-w-[90vw]">
      {toasts.map((t) => {
        const border =
          t.tone === "success"
            ? "border-[#4e8b28] bg-[#f1f9ec] text-[#214f18]"
            : t.tone === "error"
              ? "border-[#b91c1c] bg-[#fdf1f1] text-[#6e1515]"
              : t.tone === "warning"
                ? "border-[#b45309] bg-[#fef7ea] text-[#6e3406]"
                : "border-[#1f5fb8] bg-[#eef4fc] text-[#143c75]";
        const Icon = t.tone === "success" ? CheckCircle2 : t.tone === "info" ? Info : AlertTriangle;
        return (
          <div key={t.id} className={`border shadow-lg px-2.5 py-2 text-[11px] flex items-start gap-2 ${border}`}>
            <Icon className="size-4 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <div className="font-semibold leading-tight">{t.title}</div>
              <div className="text-[10px] mt-0.5 break-words opacity-90">{t.message}</div>
            </div>
            <button type="button" onClick={() => dismissToast(t.id)} className="opacity-70 hover:opacity-100 cursor-pointer">
              <X className="size-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}

export function App() {
  const qc = useQueryClient();
  const { page, instructorMode } = useConsole();
  const [mobileNav, setMobileNav] = useState(false);

  useEffect(() => {
    eventRouter.init(qc);
    return () => eventRouter.destroy();
  }, [qc]);

  const renderPage = () => {
    switch (page) {
      case "overview":
        return <OverviewPage />;
      case "tasks":
        return <TasksPage />;
      case "hardware":
        return <HardwarePage />;
      case "ldevs":
        return <LdevsPage />;
      case "pools":
        return <PoolsPage />;
      case "parity-groups":
        return <ParityGroupsPage />;
      case "resource-groups":
        return <ResourceGroupsPage />;
      case "external-storage":
        return <ExternalStoragePage />;
      case "volume-migration":
        return <VolumeMigrationPage />;
      case "san":
        return <SanPage />;
      case "local-replication":
        return <LocalReplicationPage />;
      case "remote-replication":
        return <RemoteReplicationPage defaultTab="TC" />;
      case "journals-quorums":
        return <RemoteReplicationPage defaultTab="JOURNALS" />;
      case "monitoring":
        return <MonitoringPage defaultTab="HEALTH" />;
      case "alerts":
        return <MonitoringPage defaultTab="ALERTS" />;
      case "sims":
        return <MonitoringPage defaultTab="SIMS" />;
      case "performance":
        return <MonitoringPage defaultTab="PERFORMANCE" />;
      case "snapshots-replay":
        return <SnapshotsReplayPage />;
      case "training":
        return <TrainingPage />;
      case "faults":
        return instructorMode ? <FaultsPage /> : <OverviewPage />;
      case "cci-terminal":
        return <CciTerminalPage />;
      case "users-audit":
        return <UsersAuditPage />;
      case "diagnostics":
        return <DiagnosticsPage />;
      default:
        return <OverviewPage />;
    }
  };

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#eef0f2]">
      <TopHeader onToggleMobileNav={() => setMobileNav((v) => !v)} />

      <div className="flex flex-1 min-h-0 overflow-hidden">
        <ExplorerSidebar mobileOpen={mobileNav} onCloseMobile={() => setMobileNav(false)} />
        <main className="flex flex-1 min-w-0 min-h-0 flex-col overflow-hidden bg-[#eef0f2]">
          {renderPage()}
        </main>
      </div>

      <StatusBar />
      <HelpDialog />
      <ToastRack />
    </div>
  );
}
export default App;
