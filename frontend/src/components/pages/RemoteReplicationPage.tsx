import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Scissors, RefreshCw, ArrowRightLeft, Trash2 } from "lucide-react";
import {
  useJournalsQuery,
  useOverviewQuery,
  useQuorumsQuery,
  useRemotePairsQuery,
  useStorageQuery,
} from "@/api/queries";
import { arrayRestApi } from "@/api/client";
import { apiConfig } from "@/api/config";
import type { JournalResponse, QuorumResponse, RemoteMirrorCopyPairResponse } from "@/api/types";
import { formatLdevSn, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage, SummaryPanel } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusOrb } from "@/components/sn/StatusDot";
import { ConfirmDialog, WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

type RemoteTab = "TC" | "UR" | "GAD" | "JOURNALS" | "QUORUMS";

export function RemoteReplicationPage({ defaultTab = "TC" }: { defaultTab?: RemoteTab }) {
  const qc = useQueryClient();
  const { recordTask, pushToast, consumeSubTabHint, triggerAction, clearQuickAction } = useConsole();
  const overview = useOverviewQuery();
  const pairs = useRemotePairsQuery();
  const journals = useJournalsQuery();
  const quorums = useQuorumsQuery();
  const storage = useStorageQuery();

  const [tab, setTab] = useState<RemoteTab>(defaultTab);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  // Create pair wizard
  const [createOpen, setCreateOpen] = useState(false);
  const [copyType, setCopyType] = useState<"TC" | "UR" | "GAD">("TC");
  const [pvol, setPvol] = useState("8");
  const [svol, setSvol] = useState("8");
  const [remoteSerial, setRemoteSerial] = useState("900002");
  const [fenceLevel, setFenceLevel] = useState("DATA");
  const [journalId, setJournalId] = useState("0");
  const [quorumId, setQuorumId] = useState("0");

  // Create journal / quorum
  const [jOpen, setJOpen] = useState(false);
  const [jId, setJId] = useState("1");
  const [jOverflow, setJOverflow] = useState("60");
  const [jInflow, setJInflow] = useState(true);

  const [qOpen, setQOpen] = useState(false);
  const [qId, setQId] = useState("1");
  const [qTimeout, setQTimeout] = useState("40");
  const [qExtLdev, setQExtLdev] = useState("12");

  const [delTarget, setDelTarget] = useState<{ kind: "PAIR" | "JOURNAL" | "QUORUM"; id: string; label: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  useEffect(() => {
    const hint = consumeSubTabHint();
    if (hint && ["TC", "UR", "GAD", "JOURNALS", "QUORUMS"].includes(hint)) {
      setTab(hint as RemoteTab);
    } else {
      setTab(defaultTab);
    }
    setSelectedIds([]);
  }, [defaultTab, consumeSubTabHint]);

  useEffect(() => {
    if (triggerAction === "create-remote") {
      clearQuickAction();
      setErr(null);
      setCreateOpen(true);
    }
  }, [triggerAction, clearQuickAction]);

  const sid = apiConfig.storageDeviceId;

  const callApi = async (label: string, path: string, target: string, method: "POST" | "DELETE" = "POST", body?: unknown) => {
    setSubmitting(true);
    setErr(null);
    try {
      const res =
        method === "DELETE"
          ? await arrayRestApi.delete<{ jobId?: number; status?: string }>(path)
          : await arrayRestApi.post<{ jobId?: number; status?: string }>(path, body);
      recordTask({ interface: "REST", operation: label, target, status: "Completed", jobId: res?.jobId, message: `${label} completed.` });
      pushToast("success", label, `${target} completed.`);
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

  if (pairs.isLoading || journals.isLoading || quorums.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Remote Replication" breadcrumbs={["VSP 5600", "Replication", "Remote Replication"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (pairs.isError) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Remote Replication" breadcrumbs={["VSP 5600", "Replication", "Remote Replication"]} onRefresh={() => void pairs.refetch()} />
        <StateMessage kind="error" onRetry={() => void pairs.refetch()} />
      </div>
    );
  }

  const allPairs = pairs.data ?? [];
  const tcRows = allPairs.filter((p) => p.copyType === "TC");
  const urRows = allPairs.filter((p) => p.copyType === "UR");
  const gadRows = allPairs.filter((p) => p.copyType === "GAD");
  const journalRows = journals.data ?? [];
  const quorumRows = quorums.data ?? [];

  const activePairs = tab === "TC" ? tcRows : tab === "UR" ? urRows : tab === "GAD" ? gadRows : [];
  const selPair = selectedIds.length === 1 ? activePairs.find((p) => p.remoteMirrorCopyPairId === selectedIds[0]) ?? null : null;

  const pairCols: GridColumn<RemoteMirrorCopyPairResponse>[] = [
    { key: "remoteMirrorCopyPairId", header: "Pair ID", sortable: true, render: (r) => <span className="font-mono font-semibold text-[#1453a6]">{r.remoteMirrorCopyPairId}</span> },
    { key: "pvolLdevId", header: "LDEV ID (P-VOL)", sortable: true, render: (r) => <span className="font-mono">{formatLdevSn(r.pvolLdevId)}</span> },
    { key: "remoteStorageDeviceId", header: "Remote S/N", render: (r) => <span className="font-mono">{r.remoteStorageDeviceId}</span> },
    { key: "svolLdevId", header: "Remote LDEV (S-VOL)", render: (r) => <span className="font-mono">{formatLdevSn(r.svolLdevId)}</span> },
    { key: "status", header: "Status", width: "100px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "syncRate", header: "Sync %", width: "74px", align: "right", render: (r) => <span className="font-mono">{r.syncRate ?? 0}%</span> },
    {
      key: "extra",
      header: tab === "TC" ? "Fence Level" : tab === "UR" ? "Journal ID" : "Quorum ID / I/O Mode",
      render: (r) => (
        <span className="font-mono">
          {tab === "TC"
            ? r.fenceLevel ?? "—"
            : tab === "UR"
              ? r.journalId ?? "—"
              : `Q${r.quorumId ?? "—"} · ${r.ioMode ?? "—"}`}
        </span>
      ),
    },
    { key: "copyType", header: "Copy Type", width: "86px", render: (r) => <span className="font-mono">{r.copyType}</span> },
  ];

  const journalCols: GridColumn<JournalResponse>[] = [
    { key: "journalId", header: "Journal ID", width: "90px", sortable: true, render: (r) => <span className="font-mono font-semibold">JNL-{r.journalId}</span> },
    { key: "status", header: "Status", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "journalVolumeCount", header: "JNL-VOL Count", align: "right", render: (r) => <span className="font-mono">{r.journalVolumeCount}</span> },
    { key: "inflowControl", header: "Inflow Control", render: (r) => <span className="font-mono">{r.inflowControl ? "Enabled" : "Disabled"}</span> },
    { key: "dataOverflowWatch", header: "Overflow Watch (s)", align: "right", render: (r) => <span className="font-mono">{r.dataOverflowWatch}</span> },
    { key: "utilizationRate", header: "Utilization", align: "right", render: (r) => <span className="font-mono">{r.utilizationRate}%</span> },
  ];

  const quorumCols: GridColumn<QuorumResponse>[] = [
    { key: "quorumId", header: "Quorum ID", width: "90px", sortable: true, render: (r) => <span className="font-mono font-semibold">QRM-{r.quorumId}</span> },
    { key: "status", header: "Status", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "externalLdevId", header: "External / Witness LDEV", render: (r) => <span className="font-mono">{r.externalLdevId !== null && r.externalLdevId !== undefined ? formatLdevSn(r.externalLdevId) : "—"}</span> },
    { key: "timeoutSeconds", header: "Timeout (s)", align: "right", render: (r) => <span className="font-mono">{r.timeoutSeconds}</span> },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Remote Replication"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Replication", "Remote Replication"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => {
          void pairs.refetch();
          void journals.refetch();
          void quorums.refetch();
        }}
        refreshing={pairs.isFetching}
      />
      <div className="mx-2 mt-1.5 border border-[#c9b37e] bg-[#fdf9ef] px-2.5 py-1 text-[10px] text-[#594318]">
        <strong>Simulated Remote Replication:</strong> TrueCopy, Universal Replicator, and GAD state machines execute in-memory through <code>TransactionEngine</code>; no physical remote FC/TCP links or block-level replication exist.
      </div>

      {/* HDvM-SN Remote Replication summary matching ref_03.jpg */}
      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-40" rowSpan={4}>Number of Pairs</th>
              <th className="w-52">TrueCopy</th>
              <td className="font-mono w-24">{tcRows.length}</td>
              <th className="w-44">UR Journals</th>
              <td className="font-mono">{journalRows.length}</td>
            </tr>
            <tr>
              <th>Universal Replicator</th>
              <td className="font-mono">{urRows.length}</td>
              <th>GAD Quorum Disks</th>
              <td className="font-mono">{quorumRows.length}</td>
            </tr>
            <tr>
              <th>Global-Active Device</th>
              <td className="font-mono">{gadRows.length}</td>
              <th>Error / PSUE Pairs</th>
              <td className="font-mono">{allPairs.filter((p) => p.status === "PSUE").length}</td>
            </tr>
            <tr>
              <th>Total</th>
              <td className="font-mono font-semibold" colSpan={3}>{allPairs.length}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <FolderTabs
        activeId={tab}
        onChange={(id) => {
          setTab(id as RemoteTab);
          setSelectedIds([]);
        }}
        tabs={[
          { id: "TC", label: "TC Pairs", count: tcRows.length },
          { id: "UR", label: "UR Pairs", count: urRows.length },
          { id: "GAD", label: "GAD Pairs", count: gadRows.length },
          { id: "JOURNALS", label: "Journals", count: journalRows.length },
          { id: "QUORUMS", label: "Quorums", count: quorumRows.length },
        ]}
      />

      <div className="flex-1 min-h-0 flex flex-col p-2">
        {(tab === "TC" || tab === "UR" || tab === "GAD") && (
          <DataGrid
            data={activePairs}
            columns={pairCols}
            getRowId={(r) => r.remoteMirrorCopyPairId}
            selectable
            selectedIds={selectedIds}
            onSelectionChange={setSelectedIds}
            filterText={(r) => `${r.remoteMirrorCopyPairId} ${r.status} ${r.remoteStorageDeviceId}`}
            toolbar={
              <>
                <button
                  type="button"
                  className="sn-btn sn-btn-primary"
                  onClick={() => {
                    setCopyType(tab);
                    setErr(null);
                    setCreateOpen(true);
                  }}
                >
                  <Plus className="size-3" /> Create {tab} Pairs
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selPair || submitting}
                  onClick={() => selPair && void callApi(`Split ${selPair.copyType}`, `/v1/objects/storages/${sid}/remote-mirror-copypairs/${encodeURIComponent(selPair.remoteMirrorCopyPairId)}/actions/split/invoke`, selPair.remoteMirrorCopyPairId)}
                >
                  <Scissors className="size-3" /> Split Pairs
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selPair || submitting}
                  onClick={() => selPair && void callApi(`Resync ${selPair.copyType}`, `/v1/objects/storages/${sid}/remote-mirror-copypairs/${encodeURIComponent(selPair.remoteMirrorCopyPairId)}/actions/resync/invoke`, selPair.remoteMirrorCopyPairId)}
                >
                  <RefreshCw className="size-3" /> Resync Pairs
                </button>
                <button
                  type="button"
                  className="sn-btn"
                  disabled={!selPair || submitting}
                  onClick={() => selPair && void callApi(`Takeover ${selPair.copyType}`, `/v1/objects/storages/${sid}/remote-mirror-copypairs/${encodeURIComponent(selPair.remoteMirrorCopyPairId)}/actions/takeover/invoke`, selPair.remoteMirrorCopyPairId, "POST", { swap: true })}
                >
                  <ArrowRightLeft className="size-3" /> Takeover
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-danger"
                  disabled={!selPair}
                  onClick={() => selPair && setDelTarget({ kind: "PAIR", id: selPair.remoteMirrorCopyPairId, label: selPair.remoteMirrorCopyPairId })}
                >
                  <Trash2 className="size-3" /> Delete
                </button>
              </>
            }
          />
        )}

        {tab === "JOURNALS" && (
          <DataGrid
            data={journalRows}
            columns={journalCols}
            getRowId={(r) => String(r.journalId)}
            selectable
            selectedIds={selectedIds}
            onSelectionChange={setSelectedIds}
            toolbar={
              <>
                <button type="button" className="sn-btn sn-btn-primary" onClick={() => { setErr(null); setJOpen(true); }}>
                  <Plus className="size-3" /> Create Journal
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-danger"
                  disabled={selectedIds.length !== 1}
                  onClick={() => selectedIds[0] && setDelTarget({ kind: "JOURNAL", id: selectedIds[0], label: `Journal ${selectedIds[0]}` })}
                >
                  <Trash2 className="size-3" /> Delete Journal
                </button>
              </>
            }
          />
        )}

        {tab === "QUORUMS" && (
          <DataGrid
            data={quorumRows}
            columns={quorumCols}
            getRowId={(r) => String(r.quorumId)}
            selectable
            selectedIds={selectedIds}
            onSelectionChange={setSelectedIds}
            toolbar={
              <>
                <button type="button" className="sn-btn sn-btn-primary" onClick={() => { setErr(null); setQOpen(true); }}>
                  <Plus className="size-3" /> Create Quorum
                </button>
                <button
                  type="button"
                  className="sn-btn sn-btn-danger"
                  disabled={selectedIds.length !== 1}
                  onClick={() => selectedIds[0] && setDelTarget({ kind: "QUORUM", id: selectedIds[0], label: `Quorum ${selectedIds[0]}` })}
                >
                  <Trash2 className="size-3" /> Delete Quorum
                </button>
              </>
            }
          />
        )}
      </div>

      {/* Create Remote Pair Dialog */}
      <WizardDialog
        open={createOpen}
        title={`Create ${copyType} Remote Pair`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setCreateOpen(false)}
        submitting={submitting}
        error={err}
        finishLabel="Create Pair"
        onFinish={async () => {
          const payload: Record<string, unknown> = {
            copyType,
            pvolLdevId: Number(pvol),
            svolLdevId: Number(svol),
            remoteStorageDeviceId: remoteSerial,
          };
          if (copyType === "TC") payload.fenceLevel = fenceLevel;
          if (copyType === "UR") payload.journalId = Number(journalId);
          if (copyType === "GAD") payload.quorumId = Number(quorumId);
          const ok = await callApi(`Create ${copyType} Pair`, `/v1/objects/storages/${sid}/remote-mirror-copypairs`, `${copyType} ${pvol}→${svol}`, "POST", payload);
          if (ok) setCreateOpen(false);
        }}
        steps={[
          {
            label: "Remote Pair Configuration",
            content: (
              <table className="sn-summary-table">
                <tbody>
                  <tr>
                    <th className="w-44">Copy Type</th>
                    <td>
                      <select className="sn-select w-48 font-mono" value={copyType} onChange={(e) => setCopyType(e.target.value as "TC" | "UR" | "GAD")}>
                        <option value="TC">TrueCopy (TC)</option>
                        <option value="UR">Universal Replicator (UR)</option>
                        <option value="GAD">Global-Active Device (GAD)</option>
                      </select>
                    </td>
                  </tr>
                  <tr>
                    <th>P-VOL LDEV</th>
                    <td>
                      <select className="sn-select w-56 font-mono" value={pvol} onChange={(e) => setPvol(e.target.value)}>
                        {(storage.data?.ldevs ?? []).map((l) => (
                          <option key={l.ldev_id} value={String(l.ldev_id)}>{formatLdevSn(l.ldev_id)} ({l.ldev_name})</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                  <tr><th>Remote Storage S/N</th><td><input className="sn-input w-36 font-mono" value={remoteSerial} onChange={(e) => setRemoteSerial(e.target.value)} /></td></tr>
                  <tr><th>Remote S-VOL LDEV #</th><td><input type="number" className="sn-input w-28 font-mono" value={svol} onChange={(e) => setSvol(e.target.value)} /></td></tr>
                  {copyType === "TC" && (
                    <tr>
                      <th>Fence Level</th>
                      <td>
                        <select className="sn-select w-36 font-mono" value={fenceLevel} onChange={(e) => setFenceLevel(e.target.value)}>
                          <option value="DATA">DATA</option>
                          <option value="STATUS">STATUS</option>
                          <option value="NEVER">NEVER</option>
                        </select>
                      </td>
                    </tr>
                  )}
                  {copyType === "UR" && (
                    <tr><th>Journal ID</th><td><input type="number" className="sn-input w-24 font-mono" value={journalId} onChange={(e) => setJournalId(e.target.value)} /></td></tr>
                  )}
                  {copyType === "GAD" && (
                    <tr><th>Quorum ID</th><td><input type="number" className="sn-input w-24 font-mono" value={quorumId} onChange={(e) => setQuorumId(e.target.value)} /></td></tr>
                  )}
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Create Journal */}
      <WizardDialog
        open={jOpen}
        title="Create UR Journal"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setJOpen(false)}
        submitting={submitting}
        error={err}
        widthClass="max-w-[460px]"
        finishLabel="Create Journal"
        onFinish={async () => {
          const ok = await callApi("Create Journal", `/v1/objects/storages/${sid}/journals`, `JNL-${jId}`, "POST", {
            journalId: Number(jId),
            inflowControl: jInflow,
            dataOverflowWatch: Number(jOverflow),
          });
          if (ok) setJOpen(false);
        }}
        steps={[
          {
            label: "Journal Settings",
            content: (
              <table className="sn-summary-table">
                <tbody>
                  <tr><th className="w-40">Journal ID</th><td><input type="number" className="sn-input w-24 font-mono" value={jId} onChange={(e) => setJId(e.target.value)} /></td></tr>
                  <tr><th>Overflow Watch (s)</th><td><input type="number" className="sn-input w-24 font-mono" value={jOverflow} onChange={(e) => setJOverflow(e.target.value)} /></td></tr>
                  <tr>
                    <th>Inflow Control</th>
                    <td>
                      <label className="inline-flex items-center gap-1.5 text-[11px]">
                        <input type="checkbox" checked={jInflow} onChange={(e) => setJInflow(e.target.checked)} /> Enable Inflow Control
                      </label>
                    </td>
                  </tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Create Quorum */}
      <WizardDialog
        open={qOpen}
        title="Create GAD Quorum Disk"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setQOpen(false)}
        submitting={submitting}
        error={err}
        widthClass="max-w-[460px]"
        finishLabel="Create Quorum"
        onFinish={async () => {
          const ok = await callApi("Create Quorum", `/v1/objects/storages/${sid}/quorums`, `QRM-${qId}`, "POST", {
            quorumId: Number(qId),
            timeoutSeconds: Number(qTimeout),
            externalLdevId: qExtLdev ? Number(qExtLdev) : null,
          });
          if (ok) setQOpen(false);
        }}
        steps={[
          {
            label: "Quorum Settings",
            content: (
              <table className="sn-summary-table">
                <tbody>
                  <tr><th className="w-40">Quorum ID</th><td><input type="number" className="sn-input w-24 font-mono" value={qId} onChange={(e) => setQId(e.target.value)} /></td></tr>
                  <tr><th>Timeout (seconds)</th><td><input type="number" className="sn-input w-24 font-mono" value={qTimeout} onChange={(e) => setQTimeout(e.target.value)} /></td></tr>
                  <tr><th>External LDEV ID</th><td><input type="number" className="sn-input w-28 font-mono" value={qExtLdev} onChange={(e) => setQExtLdev(e.target.value)} /></td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      <ConfirmDialog
        open={Boolean(delTarget)}
        title={`Delete ${delTarget?.kind ?? "Resource"}`}
        description="Confirm permanent deletion against the VSP 5600 REST API."
        targetLabel={delTarget?.label}
        confirmLabel="Delete"
        submitting={submitting}
        error={err}
        onCancel={() => { setDelTarget(null); setErr(null); }}
        onConfirm={async () => {
          if (!delTarget) return;
          const path =
            delTarget.kind === "PAIR"
              ? `/v1/objects/storages/${sid}/remote-mirror-copypairs/${encodeURIComponent(delTarget.id)}`
              : delTarget.kind === "JOURNAL"
                ? `/v1/objects/storages/${sid}/journals/${delTarget.id}`
                : `/v1/objects/storages/${sid}/quorums/${delTarget.id}`;
          const ok = await callApi(`Delete ${delTarget.kind}`, path, delTarget.label, "DELETE");
          if (ok) {
            setDelTarget(null);
            setSelectedIds([]);
          }
        }}
      />
    </div>
  );
}
