import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Scissors, RefreshCw, ArrowRightLeft, Trash2, RotateCcw } from "lucide-react";
import { useOverviewQuery, useSiPairsQuery, useSnapshotsQuery, useStorageQuery } from "@/api/queries";
import { arrayRestApi } from "@/api/client";
import { apiConfig } from "@/api/config";
import type { LocalCopyPairResponse, SnapshotResponse } from "@/api/types";
import { formatLdevSn, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb } from "@/components/sn/StatusDot";
import { ConfirmDialog, WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

type LocalTab = "SI" | "TI";

export function LocalReplicationPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, consumeSubTabHint, triggerAction, clearQuickAction } = useConsole();
  const overview = useOverviewQuery();
  const si = useSiPairsQuery();
  const ti = useSnapshotsQuery();
  const storage = useStorageQuery();

  const [tab, setTab] = useState<LocalTab>("SI");
  const [siSel, setSiSel] = useState<string[]>([]);
  const [tiSel, setTiSel] = useState<string[]>([]);

  // Create SI wizard
  const [siOpen, setSiOpen] = useState(false);
  const [siStep, setSiStep] = useState(0);
  const [siPvol, setSiPvol] = useState("0");
  const [siSvol, setSiSvol] = useState("1");
  const [siMu, setSiMu] = useState("0");
  const [siPace, setSiPace] = useState<"slow" | "medium" | "fast">("medium");

  // Create TI wizard
  const [tiOpen, setTiOpen] = useState(false);
  const [tiPvol, setTiPvol] = useState("4");
  const [tiSvol, setTiSvol] = useState("5");
  const [tiPool, setTiPool] = useState("0");
  const [tiSnapId, setTiSnapId] = useState("10");
  const [tiGroup, setTiGroup] = useState("TI_GRP_01");

  const [confirmDel, setConfirmDel] = useState<{ kind: "SI" | "TI"; id: string; label: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  useEffect(() => {
    const hint = consumeSubTabHint();
    if (hint === "SI" || hint === "TI") setTab(hint);
  }, [consumeSubTabHint]);

  useEffect(() => {
    if (triggerAction === "create-si") {
      clearQuickAction();
      setTab("SI");
      setErr(null);
      setSiStep(0);
      setSiOpen(true);
    } else if (triggerAction === "create-ti") {
      clearQuickAction();
      setTab("TI");
      setErr(null);
      setTiOpen(true);
    }
  }, [triggerAction, clearQuickAction]);

  const sid = apiConfig.storageDeviceId;

  const invokeAction = async (label: string, path: string, target: string, method: "POST" | "DELETE" = "POST") => {
    setSubmitting(true);
    setErr(null);
    try {
      const res =
        method === "DELETE"
          ? await arrayRestApi.delete<{ jobId?: number; status?: string }>(path)
          : await arrayRestApi.post<{ jobId?: number; status?: string }>(path);
      recordTask({
        interface: "REST",
        operation: label,
        target,
        status: "Completed",
        jobId: res?.jobId,
        message: `${label} succeeded (${res?.status ?? "Completed"}).`,
      });
      pushToast("success", label, `${target} updated.`);
      await qc.invalidateQueries();
      return true;
    } catch (e) {
      const info = toBackendErrorInfo(e);
      setErr(info);
      recordTask({ interface: "REST", operation: label, target, status: "Failed", message: info.message, error: info });
      pushToast("error", `${label} Failed`, info.message);
      return false;
    } finally {
      setSubmitting(false);
    }
  };

  if (si.isLoading || ti.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Local Replication" breadcrumbs={["VSP 5600", "Replication", "Local Replication"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (si.isError || ti.isError) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Local Replication" breadcrumbs={["VSP 5600", "Replication", "Local Replication"]} onRefresh={() => { void si.refetch(); void ti.refetch(); }} />
        <StateMessage kind="error" onRetry={() => { void si.refetch(); void ti.refetch(); }} />
      </div>
    );
  }

  const siRows = si.data ?? [];
  const tiRows = ti.data ?? [];
  const getTiKey = (r: SnapshotResponse) => `${r.pvolLdevId}:${r.svolLdevId ?? "none"}:${r.snapshotId}`;
  const selSiRow = siSel.length === 1 ? siRows.find((r) => r.localCopyPairId === siSel[0]) ?? null : null;
  const selTiRow = tiSel.length === 1 ? tiRows.find((r) => getTiKey(r) === tiSel[0]) ?? null : null;

  const siCols: GridColumn<LocalCopyPairResponse>[] = [
    { key: "localCopyPairId", header: "Pair ID", sortable: true, render: (r) => <span className="font-mono font-semibold text-[#1453a6]">{r.localCopyPairId}</span> },
    { key: "pvolLdevId", header: "P-VOL", sortable: true, render: (r) => <span className="font-mono">{formatLdevSn(r.pvolLdevId)}</span> },
    { key: "svolLdevId", header: "S-VOL", sortable: true, render: (r) => <span className="font-mono">{formatLdevSn(r.svolLdevId)}</span> },
    { key: "muNumber", header: "MU#", width: "60px", align: "center", render: (r) => <span className="font-mono">{r.muNumber}</span> },
    { key: "status", header: "Status", width: "100px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "copyOperation", header: "Copy Operation", render: (r) => <span className="font-mono">{r.copyOperation}</span> },
    { key: "syncRate", header: "Sync %", width: "80px", align: "right", render: (r) => <span className="font-mono">{r.syncRate}%</span> },
    { key: "consistencyGroupId", header: "CTG", width: "65px", align: "center", render: (r) => <span className="font-mono">{r.consistencyGroupId ?? "—"}</span> },
  ];

  const tiCols: GridColumn<SnapshotResponse>[] = [
    { key: "snapshotId", header: "Snapshot ID", width: "92px", sortable: true, render: (r) => <span className="font-mono font-semibold text-[#1453a6]">#{r.snapshotId}</span> },
    { key: "pvolLdevId", header: "P-VOL", sortable: true, render: (r) => <span className="font-mono">{formatLdevSn(r.pvolLdevId)}</span> },
    { key: "svolLdevId", header: "S-VOL (V-VOL)", sortable: true, render: (r) => <span className="font-mono">{r.svolLdevId !== null ? formatLdevSn(r.svolLdevId) : "UNASSIGNED"}</span> },
    { key: "poolId", header: "Pool ID", width: "70px", align: "center", render: (r) => <span className="font-mono">{r.poolId}</span> },
    { key: "pairType", header: "Type", width: "100px", render: (r) => <span className="font-mono">{r.pairType}</span> },
    { key: "status", header: "Status", width: "100px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "snapshotGroupName", header: "Snapshot Group", render: (r) => <span>{r.snapshotGroupName || "—"}</span> },
    { key: "concordanceRate", header: "Concordance", width: "95px", align: "right", render: (r) => <span className="font-mono">{r.concordanceRate}%</span> },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Local Replication"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Replication", "Local Replication"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => { void si.refetch(); void ti.refetch(); }}
        refreshing={si.isFetching || ti.isFetching}
      />
      <div className="mx-2 mt-1.5 border border-[#c9b37e] bg-[#fdf9ef] px-2.5 py-1 text-[10px] text-[#594318]">
        <strong>Simulated Replication:</strong> Pair state transitions, copy rates, and dependencies execute through <code>TransactionEngine</code> against <code>CanonicalStateTree</code>; no block-level data copying is performed.
      </div>

      {/* HDvM-SN Summary matching ref_09.jpg */}
      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-40" rowSpan={3}>Number of Pairs</th>
              <th className="w-48">ShadowImage</th>
              <td className="font-mono w-24">{siRows.length}</td>
              <th className="w-48">PSUE Error Pairs</th>
              <td className="font-mono">
                {siRows.filter((r) => r.status === "PSUE").length + tiRows.filter((r) => r.status === "PSUE").length}
              </td>
            </tr>
            <tr>
              <th>Thin Image</th>
              <td className="font-mono">{tiRows.length}</td>
              <th>Active Copying</th>
              <td className="font-mono">
                {siRows.filter((r) => r.status === "COPY").length + tiRows.filter((r) => r.status === "COPY").length}
              </td>
            </tr>
            <tr>
              <th>Total</th>
              <td className="font-mono font-semibold" colSpan={3}>{siRows.length + tiRows.length}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <FolderTabs
        activeId={tab}
        onChange={(id) => setTab(id as LocalTab)}
        tabs={[
          { id: "SI", label: "SI Pairs", count: siRows.length },
          { id: "TI", label: "TI Snapshots", count: tiRows.length },
        ]}
      />

      <div className="flex-1 min-h-0 flex flex-col p-2">
        {tab === "SI" ? (
          <DataGrid
            data={siRows}
            columns={siCols}
            getRowId={(r) => r.localCopyPairId}
            selectable
            selectedIds={siSel}
            onSelectionChange={setSiSel}
            filterText={(r) => `${r.localCopyPairId} ${formatLdevSn(r.pvolLdevId)} ${formatLdevSn(r.svolLdevId)} ${r.status}`}
            toolbar={
              <>
                <button type="button" className="sn-btn sn-btn-primary" onClick={() => { setErr(null); setSiStep(0); setSiOpen(true); }}>
                  <Plus className="size-3" /> Create SI Pair
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selSiRow || submitting}
                  onClick={() => selSiRow && void invokeAction("Split SI Pair", `/v1/objects/storages/${sid}/local-copypairs/${encodeURIComponent(selSiRow.localCopyPairId)}/actions/split/invoke`, selSiRow.localCopyPairId)}
                >
                  <Scissors className="size-3" /> Split
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selSiRow || submitting}
                  onClick={() => selSiRow && void invokeAction("Resync SI Pair", `/v1/objects/storages/${sid}/local-copypairs/${encodeURIComponent(selSiRow.localCopyPairId)}/actions/resync/invoke`, selSiRow.localCopyPairId)}
                >
                  <RefreshCw className="size-3" /> Resync
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selSiRow || submitting}
                  onClick={() => selSiRow && void invokeAction("Swap SI Pair", `/v1/objects/storages/${sid}/local-copypairs/${encodeURIComponent(selSiRow.localCopyPairId)}/actions/swap/invoke`, selSiRow.localCopyPairId)}
                >
                  <ArrowRightLeft className="size-3" /> Swap
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-danger"
                  disabled={!selSiRow}
                  onClick={() => selSiRow && setConfirmDel({ kind: "SI", id: selSiRow.localCopyPairId, label: selSiRow.localCopyPairId })}
                >
                  <Trash2 className="size-3" /> Delete
                </button>
              </>
            }
          />
        ) : (
          <DataGrid
            data={tiRows}
            columns={tiCols}
            getRowId={getTiKey}
            selectable
            selectedIds={tiSel}
            onSelectionChange={setTiSel}
            filterText={(r) => `${r.snapshotId} ${formatLdevSn(r.pvolLdevId)} ${r.svolLdevId !== null ? formatLdevSn(r.svolLdevId) : "UNASSIGNED"} ${r.snapshotGroupName ?? ""} ${r.status}`}
            toolbar={
              <>
                <button type="button" className="sn-btn sn-btn-primary" onClick={() => {
                  const maxSnap = tiRows.reduce((m, s) => Math.max(m, s.snapshotId), 0);
                  setTiSnapId(String(maxSnap + 1));
                  setErr(null);
                  setTiOpen(true);
                }}>
                  <Plus className="size-3" /> Create Snapshot
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selTiRow || submitting}
                  onClick={() => selTiRow && void invokeAction("Split Snapshot", `/v1/objects/storages/${sid}/snapshots/${selTiRow.snapshotId}/actions/split/invoke`, `Snap #${selTiRow.snapshotId}`)}
                >
                  <Scissors className="size-3" /> Split
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selTiRow || submitting}
                  onClick={() => selTiRow && void invokeAction("Restore Snapshot", `/v1/objects/storages/${sid}/snapshots/${selTiRow.snapshotId}/actions/restore/invoke`, `Snap #${selTiRow.snapshotId}`)}
                >
                  <RotateCcw className="size-3" /> Restore
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-danger"
                  disabled={!selTiRow}
                  onClick={() => selTiRow && setConfirmDel({ kind: "TI", id: String(selTiRow.snapshotId), label: `Snapshot #${selTiRow.snapshotId}` })}
                >
                  <Trash2 className="size-3" /> Delete
                </button>
              </>
            }
          />
        )}
      </div>

      {/* Create SI Pair Wizard */}
      <WizardDialog
        open={siOpen}
        title="Create ShadowImage (SI) Pair"
        currentStep={siStep}
        onStepChange={setSiStep}
        onClose={() => setSiOpen(false)}
        submitting={submitting}
        error={err}
        finishLabel="Create Pair"
        onFinish={async () => {
          setSubmitting(true);
          setErr(null);
          try {
            const res = await arrayRestApi.post<{ jobId?: number; status?: string }>(
              `/v1/objects/storages/${sid}/local-copypairs`,
              {
                pvolLdevId: Number(siPvol),
                svolLdevId: Number(siSvol),
                muNumber: Number(siMu),
                copyPace: siPace,
              }
            );
            recordTask({ interface: "REST", operation: "Create SI Pair", target: `${siPvol}→${siSvol}`, status: "Completed", jobId: res.jobId, message: "ShadowImage pair created." });
            pushToast("success", "SI Pair Created", `P-VOL ${siPvol} → S-VOL ${siSvol}`);
            await qc.invalidateQueries();
            setSiOpen(false);
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Pair Parameters",
            content: (
              <table className="sn-summary-table">
                <tbody>
                  <tr>
                    <th className="w-40">P-VOL LDEV</th>
                    <td>
                      <select className="sn-select w-64 font-mono" value={siPvol} onChange={(e) => setSiPvol(e.target.value)}>
                        {(storage.data?.ldevs ?? []).map((l) => (
                          <option key={l.ldev_id} value={String(l.ldev_id)}>{formatLdevSn(l.ldev_id)} ({l.ldev_name})</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                  <tr>
                    <th>S-VOL LDEV</th>
                    <td>
                      <select className="sn-select w-64 font-mono" value={siSvol} onChange={(e) => setSiSvol(e.target.value)}>
                        {(storage.data?.ldevs ?? []).map((l) => (
                          <option key={l.ldev_id} value={String(l.ldev_id)}>{formatLdevSn(l.ldev_id)} ({l.ldev_name})</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                  <tr>
                    <th>MU Number</th>
                    <td>
                      <select className="sn-select w-44 font-mono" value={siMu} onChange={(e) => setSiMu(e.target.value)}>
                        <option value="0">0 (MU0)</option>
                        <option value="1">1 (MU1)</option>
                        <option value="2">2 (MU2)</option>
                      </select>
                      <span className="ml-2 text-[10px] text-[#5b626c]">Valid range: 0, 1, or 2 (max 3 S-VOLs per P-VOL)</span>
                    </td>
                  </tr>
                  <tr>
                    <th>Copy Pace</th>
                    <td>
                      <select className="sn-select w-44" value={siPace} onChange={(e) => setSiPace(e.target.value as "slow" | "medium" | "fast")}>
                        <option value="slow">Slow (Modeled pace 1)</option>
                        <option value="medium">Medium (Modeled pace 3)</option>
                        <option value="fast">Fast (Modeled pace 15)</option>
                      </select>
                      <span className="ml-2 text-[10px] text-[#5b626c]">Affects simulated copy progression (no real hardware rate implied)</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            ),
          },
          {
            label: "Confirm",
            content: (
              <table className="sn-summary-table">
                <tbody>
                  <tr><th className="w-40">P-VOL</th><td className="font-mono">{formatLdevSn(Number(siPvol))}</td></tr>
                  <tr><th>S-VOL</th><td className="font-mono">{formatLdevSn(Number(siSvol))}</td></tr>
                  <tr><th>MU# / Copy Pace</th><td className="font-mono">MU {siMu} · Pace {siPace}</td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Create TI Snapshot Wizard */}
      <WizardDialog
        open={tiOpen}
        title="Create Thin Image (TI) Snapshot"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setTiOpen(false)}
        submitting={submitting}
        error={err}
        finishLabel="Create Snapshot"
        widthClass="max-w-[520px]"
        onFinish={async () => {
          setSubmitting(true);
          setErr(null);
          try {
            const res = await arrayRestApi.post<{ jobId?: number }>(
              `/v1/objects/storages/${sid}/snapshots`,
              {
                pvolLdevId: Number(tiPvol),
                svolLdevId: Number(tiSvol),
                poolId: Number(tiPool),
                snapshotId: Number(tiSnapId),
                snapshotGroupName: tiGroup,
              }
            );
            recordTask({ interface: "REST", operation: "Create TI Snapshot", target: `Snap #${tiSnapId}`, status: "Completed", jobId: res.jobId, message: "Thin Image snapshot created." });
            pushToast("success", "Snapshot Created", `Snapshot #${tiSnapId}`);
            await qc.invalidateQueries();
            setTiOpen(false);
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setSubmitting(false);
          }
        }}
        steps={[
          {
            label: "Snapshot Parameters",
            content: (
              <table className="sn-summary-table">
                <tbody>
                  <tr><th className="w-40">P-VOL LDEV</th><td><input type="number" className="sn-input w-28 font-mono" value={tiPvol} onChange={(e) => setTiPvol(e.target.value)} /></td></tr>
                  <tr><th>S-VOL LDEV</th><td><input type="number" className="sn-input w-28 font-mono" value={tiSvol} onChange={(e) => setTiSvol(e.target.value)} /></td></tr>
                  <tr><th>Snapshot Pool ID</th><td><input type="number" className="sn-input w-28 font-mono" value={tiPool} onChange={(e) => setTiPool(e.target.value)} /></td></tr>
                  <tr><th>Snapshot ID</th><td><input type="number" className="sn-input w-28 font-mono" value={tiSnapId} onChange={(e) => setTiSnapId(e.target.value)} /></td></tr>
                  <tr><th>Group Name</th><td><input className="sn-input w-48" value={tiGroup} onChange={(e) => setTiGroup(e.target.value)} /></td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      <ConfirmDialog
        open={Boolean(confirmDel)}
        title={`Delete ${confirmDel?.kind === "SI" ? "ShadowImage Pair" : "Thin Image Snapshot"}`}
        description="This permanently removes the copy relationship via the Hitachi Configuration Manager REST endpoint."
        targetLabel={confirmDel?.label}
        confirmLabel="Delete"
        submitting={submitting}
        error={err}
        onCancel={() => { setConfirmDel(null); setErr(null); }}
        onConfirm={async () => {
          if (!confirmDel) return;
          const path =
            confirmDel.kind === "SI"
              ? `/v1/objects/storages/${sid}/local-copypairs/${encodeURIComponent(confirmDel.id)}`
              : `/v1/objects/storages/${sid}/snapshots/${confirmDel.id}`;
          const ok = await invokeAction(`Delete ${confirmDel.kind}`, path, confirmDel.label, "DELETE");
          if (ok) {
            setConfirmDel(null);
            setSiSel([]);
            setTiSel([]);
          }
        }}
      />
    </div>
  );
}
