import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Camera, RotateCcw, Clock, Download, FastForward } from "lucide-react";
import { useClockQuery, useOverviewQuery } from "@/api/queries";
import { simApi } from "@/api/client";
import type { AdvanceClockResponse, SimSnapshotPayload } from "@/api/types";
import { formatSimTime, nowTimeLabel } from "@/lib/format";
import { SectionHeader, SummaryPanel } from "@/components/sn/SectionLayout";
import { ConfirmDialog } from "@/components/sn/WizardDialog";
import { ErrorPanel } from "@/components/sn/ErrorPanel";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

interface SavedSnap {
  snapshotId: string;
  description: string;
  capturedAt: string;
  payload: SimSnapshotPayload;
}

export function SnapshotsReplayPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast } = useConsole();
  const overview = useOverviewQuery();
  const clock = useClockQuery();

  const [snapshots, setSnapshots] = useState<SavedSnap[]>([]);
  const [snapDesc, setSnapDesc] = useState("Baseline pre-drill state");
  const [customSeconds, setCustomSeconds] = useState("60");
  const [restoreTarget, setRestoreTarget] = useState<SavedSnap | null>(null);
  const [replayJson, setReplayJson] = useState("[]");
  const [replayResult, setReplayResult] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  const advanceClock = async (seconds: number) => {
    setBusy(true);
    setErr(null);
    try {
      const res = await simApi.post<AdvanceClockResponse>("/sim/v1/clock/advance", { seconds });
      recordTask({
        interface: "SIM",
        operation: "Advance Clock",
        target: `+${seconds}s`,
        status: "Completed",
        message: `Clock -> ${formatSimTime(res.current_time)} (${res.executed_tasks_count} tasks executed)`,
      });
      pushToast("success", "Simulation Clock Advanced", `Now at ${formatSimTime(res.current_time)}`);
      await qc.invalidateQueries();
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  const createSnapshot = async () => {
    setBusy(true);
    setErr(null);
    try {
      const id = `SNAP-${Date.now().toString(36).toUpperCase()}`;
      const snap = await simApi.post<SimSnapshotPayload>("/sim/v1/snapshots", {
        snapshotId: id,
        description: snapDesc.trim() || "Manual snapshot",
      });
      const entry: SavedSnap = {
        snapshotId: String(snap.snapshot_id ?? id),
        description: snapDesc.trim() || "Manual snapshot",
        capturedAt: nowTimeLabel(),
        payload: snap,
      };
      setSnapshots((prev) => [entry, ...prev]);
      recordTask({
        interface: "SIM",
        operation: "Create State Snapshot",
        target: entry.snapshotId,
        status: "Completed",
        message: `Captured CanonicalStateTree snapshot (${entry.description}).`,
      });
      pushToast("success", "Snapshot Captured", entry.snapshotId);
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  const restoreSnapshot = async () => {
    if (!restoreTarget) return;
    setBusy(true);
    setErr(null);
    try {
      const res = await simApi.post<{ status: string }>("/sim/v1/snapshots/restore", {
        snapshotData: restoreTarget.payload,
      });
      recordTask({
        interface: "SIM",
        operation: "Restore State Snapshot",
        target: restoreTarget.snapshotId,
        status: "Completed",
        message: `State status: ${res.status}`,
      });
      pushToast("success", "State Restored", restoreTarget.snapshotId);
      await qc.invalidateQueries();
      setRestoreTarget(null);
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  const downloadSnapshot = (s: SavedSnap) => {
    const blob = new Blob([JSON.stringify(s.payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${s.snapshotId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const runReplay = async () => {
    setBusy(true);
    setErr(null);
    setReplayResult(null);
    try {
      const parsed = JSON.parse(replayJson);
      const res = await simApi.post<Record<string, unknown>>("/sim/v1/replay", { records: parsed });
      setReplayResult(JSON.stringify(res, null, 2));
      recordTask({ interface: "SIM", operation: "Execute Replay", target: `${Array.isArray(parsed) ? parsed.length : 0} records`, status: "Completed", message: "Replay sequence executed." });
      await qc.invalidateQueries();
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Snapshots, Clock & Deterministic Replay"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"}`, "Simulation", "Snapshots & Replay"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void clock.refetch()}
      />

      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-40">Simulation Clock</th>
              <td className="font-mono font-semibold w-40">{clock.data ? formatSimTime(clock.data.current_time) : "—"}</td>
              <th className="w-32">Step Count</th>
              <td className="font-mono w-24">{clock.data?.step_count ?? 0}</td>
              <th className="w-44">Session Snapshots</th>
              <td className="font-mono">{snapshots.length}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <div className="flex-1 overflow-y-auto sn-scrollbar p-2.5 space-y-3">
        {err && <ErrorPanel error={err} onDismiss={() => setErr(null)} />}

        {/* Clock Control */}
        <section className="border border-[#b9bec5] bg-white">
          <div className="sn-title-bar flex h-6 items-center px-2.5 text-white text-[11px] font-semibold gap-1.5">
            <Clock className="size-3" /> Simulation Clock Advancement
          </div>
          <div className="p-3 flex flex-wrap items-center gap-2 text-[11px]">
            <button type="button" disabled={busy} className="sn-btn" onClick={() => void advanceClock(10)}>
              <FastForward className="size-3" /> +10s
            </button>
            <button type="button" disabled={busy} className="sn-btn" onClick={() => void advanceClock(60)}>
              <FastForward className="size-3" /> +60s
            </button>
            <button type="button" disabled={busy} className="sn-btn" onClick={() => void advanceClock(300)}>
              <FastForward className="size-3" /> +5m
            </button>
            <span className="text-[#8d949e] mx-1">|</span>
            <input
              type="number"
              min={1}
              className="sn-input w-24 font-mono"
              value={customSeconds}
              onChange={(e) => setCustomSeconds(e.target.value)}
            />
            <button
              type="button"
              disabled={busy || Number(customSeconds) <= 0}
              className="sn-btn sn-btn-primary"
              onClick={() => void advanceClock(Number(customSeconds))}
            >
              Advance Custom (s)
            </button>
          </div>
        </section>

        {/* Atomic State Snapshots */}
        <section className="border border-[#b9bec5] bg-white">
          <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white text-[11px] font-semibold">
            <span className="flex items-center gap-1.5"><Camera className="size-3" /> Array State Snapshots (/sim/v1/snapshots)</span>
          </div>
          <div className="p-3 border-b border-[#d5d8dd] bg-[#f4f6f8] flex flex-wrap items-center gap-2">
            <input
              className="sn-input w-72"
              value={snapDesc}
              onChange={(e) => setSnapDesc(e.target.value)}
              placeholder="Snapshot description..."
            />
            <button type="button" disabled={busy} onClick={() => void createSnapshot()} className="sn-btn sn-btn-primary">
              <Camera className="size-3" /> Capture Atomic Snapshot
            </button>
          </div>
          <table className="sn-table">
            <thead>
              <tr>
                <th>Snapshot ID</th>
                <th>Description</th>
                <th className="w-28">Captured</th>
                <th className="w-40">State Hash</th>
                <th className="w-44">Actions</th>
              </tr>
            </thead>
            <tbody>
              {snapshots.length === 0 ? (
                <tr><td colSpan={5} className="text-center py-8 text-[#8d949e]">No snapshots captured in this browser session yet.</td></tr>
              ) : (
                snapshots.map((s) => (
                  <tr key={s.snapshotId}>
                    <td className="font-mono font-semibold">{s.snapshotId}</td>
                    <td>{s.description}</td>
                    <td className="font-mono">{s.capturedAt}</td>
                    <td className="font-mono text-[10px]">{String(s.payload.checksum_sha256 ?? s.payload.state_hash ?? "—").slice(0, 14)}</td>
                    <td className="space-x-1">
                      <button type="button" className="sn-btn-light h-[20px] text-[10px]" onClick={() => setRestoreTarget(s)}>
                        <RotateCcw className="size-3" /> Restore
                      </button>
                      <button type="button" className="sn-btn-light h-[20px] text-[10px]" onClick={() => downloadSnapshot(s)}>
                        <Download className="size-3" /> JSON
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>

        {/* Deterministic Replay */}
        <section className="border border-[#b9bec5] bg-white">
          <div className="sn-title-bar flex h-6 items-center px-2.5 text-white text-[11px] font-semibold">
            Deterministic Replay Runner (/sim/v1/replay)
          </div>
          <div className="p-3 space-y-2">
            <p className="text-[11px] text-[#5b626c]">
              Submit a JSON array of backend-compatible <code>ReplayRecord</code> objects to replay deterministically.
            </p>
            <textarea
              className="w-full h-24 border border-[#aeb4bc] p-2 font-mono text-[11px]"
              value={replayJson}
              onChange={(e) => setReplayJson(e.target.value)}
            />
            <button type="button" disabled={busy} onClick={() => void runReplay()} className="sn-btn">
              Execute Replay Sequence
            </button>
            {replayResult && (
              <pre className="bg-[#121417] text-[#b9e29c] font-mono text-[10px] p-2.5 overflow-x-auto">
                {replayResult}
              </pre>
            )}
          </div>
        </section>
      </div>

      <ConfirmDialog
        open={Boolean(restoreTarget)}
        title="Atomically Restore Array State"
        description="This overwrites the live CanonicalStateTree in the backend with the selected snapshot."
        targetLabel={restoreTarget?.snapshotId}
        confirmLabel="Restore Snapshot"
        submitting={busy}
        error={err}
        onCancel={() => setRestoreTarget(null)}
        onConfirm={() => void restoreSnapshot()}
      />
    </div>
  );
}
