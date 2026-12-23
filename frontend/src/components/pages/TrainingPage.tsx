import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Play, Award, CheckCircle2 } from "lucide-react";
import { useOverviewQuery, useScenariosQuery, useTrainingSessionsQuery } from "@/api/queries";
import { simApi } from "@/api/client";
import type { ScenarioSummary, TrainingScoreBreakdown, TrainingSession } from "@/api/types";
import { formatSimTime, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage } from "@/components/sn/SectionLayout";
import { StatusPill } from "@/components/sn/StatusDot";
import { ErrorPanel } from "@/components/sn/ErrorPanel";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

export function TrainingPage() {
  const qc = useQueryClient();
  const { recordTask, pushToast, navigate } = useConsole();
  const overview = useOverviewQuery();
  const scenarios = useScenariosQuery();
  const sessions = useTrainingSessionsQuery();

  const [tab, setTab] = useState<"SCENARIOS" | "SESSIONS">("SCENARIOS");
  const [selectedScenario, setSelectedScenario] = useState<ScenarioSummary | null>(null);
  const [traineeId, setTraineeId] = useState("trainee-01");
  const [scoreReport, setScoreReport] = useState<{ sessionId: string; score: TrainingScoreBreakdown } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  const loadScenarioDetail = async (id: string) => {
    try {
      const detail = await simApi.get<ScenarioSummary>(`/sim/v1/scenarios/${encodeURIComponent(id)}`);
      setSelectedScenario(detail);
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    }
  };

  const startSession = async (scenarioId: string) => {
    setBusy(true);
    setErr(null);
    try {
      const ses = await simApi.post<TrainingSession>("/sim/v1/training/sessions", {
        scenarioId,
        traineeId: traineeId.trim() || "trainee-01",
      });
      recordTask({ interface: "SIM", operation: "Start Training Session", target: scenarioId, status: "Completed", message: `Session ${ses.session_id} started.` });
      pushToast("success", "Training Session Started", `${ses.session_id} (${scenarioId})`);
      await qc.invalidateQueries();
      setTab("SESSIONS");
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  const evaluateSession = async (sessionId: string) => {
    setBusy(true);
    setErr(null);
    try {
      const score = await simApi.post<TrainingScoreBreakdown>(`/sim/v1/training/sessions/${encodeURIComponent(sessionId)}/evaluate`, {});
      setScoreReport({ sessionId, score });
      recordTask({ interface: "SIM", operation: "Evaluate Session", target: sessionId, status: "Completed", message: `Score: ${score.total_score}/100` });
      pushToast("info", "Evaluation Complete", `Total Score: ${score.total_score}/100`);
      await qc.invalidateQueries();
    } catch (e) {
      setErr(toBackendErrorInfo(e));
    } finally {
      setBusy(false);
    }
  };

  if (scenarios.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Training Scenarios" breadcrumbs={["VSP 5600", "Training"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }

  const scenList = scenarios.data ?? [];
  const sesList = sessions.data ?? [];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Training Scenarios & Evaluation"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"}`, "Simulation", "Training"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => { void scenarios.refetch(); void sessions.refetch(); }}
      />

      <div className="mx-2 mt-2 border border-[#b6c8e0] bg-[#eef4fc] px-3 py-2 text-[10.5px] text-[#1a3e70] flex flex-wrap items-center justify-between gap-2">
        <div>
          <strong>How Practice Lab &amp; Training Drills Work:</strong> Clicking <em>Start Drill</em> initializes the scenario timeline and injects any required starting fault automatically. You then perform the remediation manually across the simulator pages (Parity Groups, Pools, LDEVs, Ports / Host Groups, External Storage, Replication), return to <strong>Training Sessions</strong>, and click <em>Evaluate</em> to calculate your deterministic backend score.
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button type="button" className="sn-btn-light h-[20px] text-[10px]" onClick={() => navigate("parity-groups")}>Parity Groups</button>
          <button type="button" className="sn-btn-light h-[20px] text-[10px]" onClick={() => navigate("pools")}>Pools</button>
          <button type="button" className="sn-btn-light h-[20px] text-[10px]" onClick={() => navigate("ldevs")}>LDEVs</button>
          <button type="button" className="sn-btn-light h-[20px] text-[10px]" onClick={() => navigate("san")}>Ports / Host Groups</button>
          <button type="button" className="sn-btn-light h-[20px] text-[10px]" onClick={() => navigate("external-storage")}>External Storage (UVM)</button>
        </div>
      </div>

      <FolderTabs
        activeId={tab}
        onChange={(id) => setTab(id as "SCENARIOS" | "SESSIONS")}
        tabs={[
          { id: "SCENARIOS", label: "Scenario Library", count: scenList.length },
          { id: "SESSIONS", label: "Training Sessions", count: sesList.length },
        ]}
      />

      <div className="flex-1 min-h-0 overflow-y-auto sn-scrollbar p-2.5 space-y-2.5">
        {err && <ErrorPanel error={err} onDismiss={() => setErr(null)} />}

        {tab === "SCENARIOS" ? (
          <div className="grid grid-cols-1 xl:grid-cols-[1fr_420px] gap-2.5">
            <div className="border border-[#b9bec5] bg-white">
              <div className="flex items-center justify-between bg-[#e9ecef] border-b border-[#c5c9cf] px-2.5 py-1.5 text-[11px]">
                <span className="font-semibold">Available Scenarios (Backend Registry)</span>
                <label className="inline-flex items-center gap-1.5">
                  Trainee ID:
                  <input className="sn-input h-[20px] w-32 font-mono" value={traineeId} onChange={(e) => setTraineeId(e.target.value)} />
                </label>
              </div>
              <table className="sn-table">
                <thead>
                  <tr>
                    <th>Scenario ID</th>
                    <th>Title</th>
                    <th className="w-28">Difficulty</th>
                    <th className="w-28">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {scenList.length === 0 ? (
                    <tr><td colSpan={4} className="text-center py-8 text-[#8d949e]">No scenarios registered in backend.</td></tr>
                  ) : (
                    scenList.map((sc) => (
                      <tr
                        key={sc.scenario_id}
                        className={`cursor-pointer ${selectedScenario?.scenario_id === sc.scenario_id ? "sn-row-selected" : ""}`}
                        onClick={() => void loadScenarioDetail(sc.scenario_id)}
                      >
                        <td className="font-mono font-semibold">{sc.scenario_id}</td>
                        <td>{sc.title ?? sc.name ?? sc.scenario_id}</td>
                        <td><StatusPill status={sc.difficulty ?? "INTERMEDIATE"} tone="info" /></td>
                        <td>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={(e) => {
                              e.stopPropagation();
                              void startSession(sc.scenario_id);
                            }}
                            className="sn-btn-light h-[19px] text-[10px]"
                          >
                            <Play className="size-2.5" /> Start Drill
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <div className="border border-[#b9bec5] bg-white">
              <div className="sn-title-bar flex h-6 items-center px-2.5 text-white text-[11px] font-semibold">
                Scenario Objectives &amp; Reference
              </div>
              {!selectedScenario ? (
                <div className="p-6 text-center text-[#8d949e] text-[11px]">
                  Select a scenario from the catalog to inspect objectives and prerequisites.
                </div>
              ) : (
                <div className="p-3 space-y-2.5 text-[11px]">
                  <div>
                    <div className="font-mono text-[10px] text-[#5b626c]">{selectedScenario.scenario_id}</div>
                    <div className="text-[13px] font-semibold">{selectedScenario.title ?? selectedScenario.name}</div>
                    <p className="mt-1 text-[#454b54] leading-relaxed">{selectedScenario.description}</p>
                  </div>
                  {selectedScenario.objectives && selectedScenario.objectives.length > 0 && (
                    <div>
                      <div className="font-semibold mb-1">Objectives ({selectedScenario.objectives.length})</div>
                      <ul className="space-y-1.5">
                        {selectedScenario.objectives.map((obj) => (
                          <li key={obj.objective_id} className="border border-[#d5d8dd] bg-[#f6f7f9] p-2">
                            <div className="flex items-center justify-between font-semibold">
                              <span className="flex items-center gap-1"><CheckCircle2 className="size-3 text-[#4e8b28]" /> {obj.title}</span>
                              <span className="font-mono text-[10px] text-[#1f5fb8]">{obj.points} pts</span>
                            </div>
                            <p className="text-[10px] text-[#4e5560] mt-0.5">{obj.description}</p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="space-y-2.5">
            <div className="border border-[#b9bec5] bg-white">
              <table className="sn-table">
                <thead>
                  <tr>
                    <th>Session ID</th>
                    <th>Scenario</th>
                    <th>Trainee</th>
                    <th>Status</th>
                    <th>Started</th>
                    <th className="text-right">Actions</th>
                    <th className="text-right">Score</th>
                    <th>Evaluate</th>
                  </tr>
                </thead>
                <tbody>
                  {sesList.length === 0 ? (
                    <tr><td colSpan={8} className="text-center py-8 text-[#8d949e]">No active or past training sessions.</td></tr>
                  ) : (
                    sesList.map((s) => (
                      <tr key={s.session_id}>
                        <td className="font-mono font-semibold">{s.session_id}</td>
                        <td className="font-mono">{s.scenario_id}</td>
                        <td className="font-mono">{s.trainee_id}</td>
                        <td><StatusPill status={s.status} /></td>
                        <td className="font-mono">{formatSimTime(s.start_sim_time)}</td>
                        <td className="text-right font-mono">{s.action_count}</td>
                        <td className="text-right font-mono font-semibold">{s.score ? `${s.score.total_score}/100` : "—"}</td>
                        <td>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void evaluateSession(s.session_id)}
                            className="sn-btn-light h-[19px] text-[10px]"
                          >
                            <Award className="size-3 text-[#8f6b32]" /> Evaluate
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {scoreReport && (
              <div className="border border-[#b9bec5] bg-white p-3 space-y-2">
                <div className="font-semibold text-[12px]">
                  Backend Score Breakdown — {scoreReport.sessionId} ({scoreReport.score.total_score} / 100)
                </div>
                <table className="sn-summary-table">
                  <tbody>
                    <tr>
                      <th>Objectives</th><td className="font-mono">{scoreReport.score.objective_score} / {scoreReport.score.max_objective_score}</td>
                      <th>Recovery</th><td className="font-mono">{scoreReport.score.recovery_score}</td>
                      <th>Diagnostics</th><td className="font-mono">{scoreReport.score.diagnostic_accuracy_score}</td>
                      <th>Penalty</th><td className="font-mono text-[#a81c1c]">{scoreReport.score.action_penalty}</td>
                      <th>Time Bonus</th><td className="font-mono text-[#2d6e35]">{scoreReport.score.time_bonus}</td>
                    </tr>
                  </tbody>
                </table>
                {scoreReport.score.explanation.length > 0 && (
                  <ul className="list-disc pl-5 text-[11px] font-mono text-[#3a3f46] space-y-0.5">
                    {scoreReport.score.explanation.map((line, i) => <li key={i}>{line}</li>)}
                  </ul>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
