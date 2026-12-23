import { useState } from "react";
import { RefreshCw } from "lucide-react";
import { useConsole } from "@/state/console-context";
import { arrayRestApi } from "@/api/client";
import { apiConfig } from "@/api/config";
import type { ConsoleTaskEntry, JobResponse } from "@/api/types";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { SectionHeader, SummaryPanel } from "@/components/sn/SectionLayout";
import { StatusOrb, StatusPill } from "@/components/sn/StatusDot";
import { ErrorPanel } from "@/components/sn/ErrorPanel";
import { nowTimeLabel } from "@/lib/format";

export function TasksPage() {
  const { tasks, pushToast } = useConsole();
  const [selected, setSelected] = useState<ConsoleTaskEntry | null>(null);
  const [jobDetail, setJobDetail] = useState<JobResponse | null>(null);
  const [checking, setChecking] = useState(false);

  const checkJob = async (jobId: number) => {
    setChecking(true);
    try {
      const res = await arrayRestApi.get<JobResponse>(
        `/v1/objects/storages/${apiConfig.storageDeviceId}/jobs/${jobId}`
      );
      setJobDetail(res);
      pushToast("info", `Job #${jobId}`, `Status: ${res.status}`);
    } catch {
      setJobDetail(null);
      pushToast("warning", `Job #${jobId}`, "Job record not retained on server.");
    } finally {
      setChecking(false);
    }
  };

  const columns: GridColumn<ConsoleTaskEntry>[] = [
    { key: "timestamp", header: "Time", width: "90px", render: (r) => <span className="font-mono">{r.timestamp}</span> },
    { key: "id", header: "Task ID", width: "130px", render: (r) => <span className="font-mono">{r.id}</span> },
    { key: "interface", header: "Interface", width: "80px", render: (r) => <StatusPill status={r.interface} tone="info" /> },
    { key: "operation", header: "Operation", sortable: true, render: (r) => <span className="font-semibold">{r.operation}</span> },
    { key: "target", header: "Target", sortable: true, render: (r) => <span className="font-mono">{r.target}</span> },
    { key: "jobId", header: "Job ID", width: "70px", render: (r) => <span className="font-mono">{r.jobId ?? "—"}</span> },
    { key: "status", header: "Status", width: "100px", sortable: true, render: (r) => <StatusOrb status={r.status} /> },
    { key: "message", header: "Result Message", render: (r) => <span className="truncate block max-w-[320px]">{r.message}</span> },
  ];

  const completed = tasks.filter((t) => t.status === "Completed").length;
  const failed = tasks.filter((t) => t.status === "Failed").length;

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Tasks (Session Operation History)"
        breadcrumbs={["VSP 5600", "Tasks"]}
        lastUpdated={nowTimeLabel()}
      />
      <SummaryPanel>
        <table className="sn-summary-table">
          <tbody>
            <tr>
              <th className="w-36">Total Operations</th>
              <td className="font-mono w-24">{tasks.length}</td>
              <th className="w-36">Completed</th>
              <td className="font-mono w-24 text-[#2d6e35] font-semibold">{completed}</td>
              <th className="w-36">Failed</th>
              <td className="font-mono text-[#a81c1c] font-semibold">{failed}</td>
            </tr>
          </tbody>
        </table>
      </SummaryPanel>

      <div className="flex-1 min-h-0 flex flex-col p-2 gap-2">
        <DataGrid
          data={tasks}
          columns={columns}
          getRowId={(r) => r.id}
          onRowClick={(r) => {
            setSelected(r);
            setJobDetail(null);
          }}
          activeRowId={selected?.id ?? null}
          filterText={(r) => `${r.id} ${r.operation} ${r.target} ${r.status} ${r.message}`}
          emptyText="No operations executed in this session yet."
        />
        {selected && (
          <div className="border border-[#b9bec5] bg-white p-3 space-y-2 shrink-0">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] font-semibold">
                {selected.id} — {selected.operation} ({selected.target})
              </span>
              {selected.jobId !== undefined && (
                <button
                  type="button"
                  disabled={checking}
                  onClick={() => void checkJob(selected.jobId!)}
                  className="sn-btn-light"
                >
                  <RefreshCw className={`size-3 ${checking ? "animate-spin" : ""}`} />
                  Query Job #{selected.jobId}
                </button>
              )}
            </div>
            {selected.error ? (
              <ErrorPanel error={selected.error} title="Backend Error Details" />
            ) : (
              <div className="font-mono text-[11px] bg-[#f4f6f8] border border-[#d5d8dd] p-2">
                {selected.message}
              </div>
            )}
            {jobDetail && (
              <div className="font-mono text-[10px] bg-[#eef4fc] border border-[#a8c4e8] p-2">
                REST Job #{jobDetail.jobId} · Status: <strong>{jobDetail.status}</strong>
                {jobDetail.affectedResources?.length ? ` · Resources: ${jobDetail.affectedResources.join(", ")}` : ""}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
