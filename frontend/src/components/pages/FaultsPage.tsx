import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import { useClockQuery, useFaultsQuery, useOverviewQuery } from "@/api/queries";
import { simApi } from "@/api/client";
import type { FaultRecord } from "@/api/types";
import { formatSimTime, nowTimeLabel } from "@/lib/format";
import { SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusPill } from "@/components/sn/StatusDot";
import { WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

const FAULT_TARGET_TYPES: Record<string, string> = {
  DRIVE_FAILURE: "DRIVE",
  CONTROLLER_FAILURE: "CONTROLLER",
  PORT_FAILURE: "PORT",
  FC_PORT_LINK_DOWN: "PORT",
  HOST_PATH_FAILED: "HOST_PATH",
  PARITY_GROUP_DEGRADED: "PARITY_GROUP",
  POOL_DEPLETED: "POOL",
  LDEV_BLOCKED: "LDEV",
  TC_REMOTE_PATH_FAILED: "REMOTE_PATH",
  UR_JOURNAL_FULL: "UR_JOURNAL",
  GAD_QUORUM_COMM_LOST: "GAD_QUORUM",
  TI_POOL_FULL: "POOL",
  SI_SUSPEND_ERROR: "SI_PAIR",
};

const FAULT_TYPES = Object.keys(FAULT_TARGET_TYPES);

export function FaultsPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast } = useConsole();
  const overview = useOverviewQuery();
  const clock = useClockQuery();
  const [activeOnly, setActiveOnly] = useState(false);
  const faults = useFaultsQuery(activeOnly);

  const [open, setOpen] = useState(false);
  const [scheduleMode, setScheduleMode] = useState(false);
  const [faultType, setFaultType] = useState("DRIVE_FAILURE");
  const [targetType, setTargetType] = useState("DRIVE");
  const [targetId, setTargetId] = useState("DRV-00-00");
  const [severity, setSeverity] = useState("CRITICAL");
  const [triggerTime, setTriggerTime] = useState("60");
  const [selected, setSelected] = useState<FaultRecord | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  const submitFault = async () => {
    setBusy(true);
    setErr(null);
    try {
      if (scheduleMode) {
        const res = await simApi.post<{ faultId: string; status: string }>("/sim/v1/faults/schedule", {
          faultType,
          targetType: targetType.trim() || FAULT_TARGET_TYPES[faultType] || "DRIVE",
          targetId: targetId.trim(),
          severity,
          triggerTime: Math.floor(Number(triggerTime)),
        });
        recordTask({ interface: "SIM", operation: "Schedule Fault", target: `${faultType} @ ${targetId}`, status: "Completed", message: `Scheduled ${res.faultId} at ${formatSimTime(Math.floor(Number(triggerTime)))}` });
        pushToast("warning", "Fault Scheduled", `${res.faultId} at ${formatSimTime(Math.floor(Number(triggerTime)))}`);
      } else {
        const res = await simApi.post<{ faultId: string; status: string }>("/sim/v1/faults", {
          faultType,
          targetType: targetType.trim() || FAULT_TARGET_TYPES[faultType] || "DRIVE",
          targetId: targetId.trim(),
          severity,
        });
        recordTask({ interface: "SIM", operation: "Inject Fault", target: `${faultType} @ ${targetId}`, status: "Completed", message: `Fault ${res.faultId} is ACTIVE` });
        pushToast("warning", "Fault Injected", `${res.faultId} (${faultType})`);
      }
      await qc.invalidateQueries();
      setOpen(false);
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  const recoverFault = async (f: FaultRecord) => {
    setBusy(true);
    try {
      await simApi.post(`/sim/v1/faults/${encodeURIComponent(f.fault_id)}/recover`, { recoveryType: "OPERATOR" });
      recordTask({ interface: "SIM", operation: "Recover Fault", target: f.fault_id, status: "Completed", message: `Cleared ${f.fault_type} on ${f.target_id}` });
      pushToast("success", "Fault Recovered", `${f.fault_id} cleared`);
      await qc.invalidateQueries();
    } catch (e) {
      pushToast("error", "Recovery Failed", toBackendErrorInfo(e).message);
    } finally {
      setBusy(false);
    }
  };

  if (faults.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Fault Injection (Instructor)" breadcrumbs={["VSP 5600", "Simulation", "Fault Injection"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }

  const rows = faults.data ?? [];
  const cols: GridColumn<FaultRecord>[] = [
    { key: "fault_id", header: "Fault ID", width: "110px", sortable: true, render: (r) => <span className="font-mono font-semibold">{r.fault_id}</span> },
    { key: "fault_type", header: "Fault Type", sortable: true, render: (r) => <span className="font-mono">{r.fault_type}</span> },
    { key: "domain", header: "Domain", width: "105px", render: (r) => <span className="font-mono">{r.domain}</span> },
    { key: "target_id", header: "Target ID", width: "110px", render: (r) => <span className="font-mono">{r.target_id}</span> },
    { key: "severity", header: "Severity", width: "90px", render: (r) => <StatusPill status={r.severity} /> },
    { key: "state", header: "Lifecycle State", width: "110px", render: (r) => <StatusPill status={r.state} /> },
    { key: "trigger_time", header: "Trigger Time", width: "96px", render: (r) => <span className="font-mono">{formatSimTime(r.trigger_time)}</span> },
    {
      key: "action",
      header: "Recovery",
      width: "95px",
      render: (r) =>
        r.state === "ACTIVE" || r.state === "SCHEDULED" ? (
          <button
            type="button"
            disabled={busy}
            onClick={(e) => {
              e.stopPropagation();
              void recoverFault(r);
            }}
            className="sn-btn-light h-[19px] text-[10px]"
          >
            <CheckCircle2 className="size-3 text-[#3a7a42]" /> Recover
          </button>
        ) : (
          <span className="text-[#8d949e] font-mono text-[10px]">Cleared</span>
        ),
    },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Fault Injection (Instructor Only)"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"}`, "Simulation", "Fault Injection"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void faults.refetch()}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-36">Mode</th>
              <td className="w-40 font-semibold text-[#9a4b06]">Instructor Active</td>
              <th className="w-36">Displayed Faults</th>
              <td className="font-mono w-24">{rows.length}</td>
              <th className="w-36">Active</th>
              <td className="font-mono w-24 text-[#a81c1c] font-semibold">{rows.filter((r) => r.state === "ACTIVE").length}</td>
              <th className="w-36">Current Clock</th>
              <td className="font-mono">{clock.data ? formatSimTime(clock.data.current_time) : "—"}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2">
        <DataGrid
          data={rows}
          columns={cols}
          getRowId={(r) => r.fault_id}
          onRowClick={(r) => setSelected(r)}
          activeRowId={selected?.fault_id ?? null}
          filterText={(r) => `${r.fault_id} ${r.fault_type} ${r.target_id} ${r.state}`}
          emptyText="No faults recorded."
          toolbar={
            <>
              <button type="button" className="sn-btn sn-btn-danger" onClick={() => { setErr(null); setScheduleMode(false); setOpen(true); }}>
                <AlertTriangle className="size-3" /> Inject Fault Now
              </button>
              <button type="button" className="sn-btn" onClick={() => { setErr(null); setScheduleMode(true); setTriggerTime(String((clock.data?.current_time ?? 0) + 60)); setOpen(true); }}>
                <Clock className="size-3" /> Schedule Fault
              </button>
              <label className="inline-flex items-center gap-1.5 ml-2 text-[11px] cursor-pointer">
                <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} />
                Active only
              </label>
            </>
          }
        />

        {selected && (
          <div className="shrink-0 border border-[#b9bec5] bg-white p-2.5 text-[11px]">
            <div className="font-mono font-semibold mb-1">
              {selected.fault_id} — {selected.fault_type} on {selected.target_id}
            </div>
            <div className="text-[#4e5560]">{selected.description || "No additional description."}</div>
            {selected.propagated_effects && selected.propagated_effects.length > 0 && (
              <div className="mt-1.5 font-mono text-[10px] text-[#9c1b1b]">
                Propagated Effects: {selected.propagated_effects.join(" | ")}
              </div>
            )}
          </div>
        )}
      </div>

      <WizardDialog
        open={open}
        title={scheduleMode ? "Schedule Fault Injection" : "Inject Fault Immediately"}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setOpen(false)}
        submitting={busy}
        error={err}
        danger={!scheduleMode}
        finishLabel={scheduleMode ? "Schedule Fault" : "Inject Fault"}
        onFinish={() => void submitFault()}
        steps={[
          {
            label: "Fault Parameters",
            canProceed: Boolean(targetId.trim()),
            content: (
              <table className="sn-summary-table">
                <tbody>
                  <tr>
                    <th className="w-40">Fault Type</th>
                    <td>
                      <select
                        className="sn-select w-64 font-mono"
                        value={faultType}
                        onChange={(e) => {
                          const next = e.target.value;
                          setFaultType(next);
                          if (FAULT_TARGET_TYPES[next]) setTargetType(FAULT_TARGET_TYPES[next]);
                        }}
                      >
                        {FAULT_TYPES.map((ft) => <option key={ft} value={ft}>{ft}</option>)}
                      </select>
                    </td>
                  </tr>
                  <tr>
                    <th>Target Type</th>
                    <td><input className="sn-input w-56 font-mono" value={targetType} onChange={(e) => setTargetType(e.target.value)} placeholder="DRIVE / PORT / POOL / LDEV" /></td>
                  </tr>
                  <tr>
                    <th>Target Resource ID</th>
                    <td><input className="sn-input w-56 font-mono" value={targetId} onChange={(e) => setTargetId(e.target.value)} placeholder="DRV-00-00 / CL1-A / 0x0000" /></td>
                  </tr>
                  <tr>
                    <th>Severity</th>
                    <td>
                      <select className="sn-select w-40 font-mono" value={severity} onChange={(e) => setSeverity(e.target.value)}>
                        <option value="CRITICAL">CRITICAL</option>
                        <option value="WARNING">WARNING</option>
                        <option value="INFO">INFO</option>
                      </select>
                    </td>
                  </tr>
                  {scheduleMode && (
                    <tr>
                      <th>Trigger Time (sim sec)</th>
                      <td><input type="number" className="sn-input w-32 font-mono" value={triggerTime} onChange={(e) => setTriggerTime(e.target.value)} /></td>
                    </tr>
                  )}
                </tbody>
              </table>
            ),
          },
        ]}
      />
    </div>
  );
}
