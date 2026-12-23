import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Copy, Check, Play, Trash2, Terminal, BookOpen } from "lucide-react";
import { apiConfig } from "@/api/config";
import { traineeApi } from "@/api/client";
import { useOverviewQuery } from "@/api/queries";
import type { CciExecResponse } from "@/api/types";
import { SectionHeader } from "@/components/sn/SectionLayout";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

interface TermEntry {
  id: string;
  ts: string;
  kind: "banner" | "cmd" | "stdout" | "stderr" | "exit";
  text: string;
  code?: number;
}

const COMMAND_GROUPS = [
  {
    label: "HORCM / Inquiry",
    cmds: ["raidqry -l", "inqraid -CLI", "raidcom get ldev", "raidcom get pool", "raidcom get port"],
  },
  {
    label: "Replication",
    cmds: [
      "pairdisplay -g SI_DEMO_GRP",
      "pairdisplay -g TC_PROD_GRP",
      "raidcom get journal",
      "raidcom get quorum",
    ],
  },
  {
    label: "Brocade FOS",
    cmds: ["switchshow", "fabricshow", "fabriclog", "zoneshow", "islshow", "porterrshow", "chassisshow"],
  },
];

export function CciTerminalPage() {
  const qc = useQueryClient();
  const overview = useOverviewQuery();
  const { recordTask } = useConsole();

  const [wsState, setWsState] = useState<"CONNECTING" | "WS_CONNECTED" | "HTTP_FALLBACK">("CONNECTING");
  const [entries, setEntries] = useState<TermEntry[]>([]);
  const [cmdInput, setCmdInput] = useState("");
  const [history, setHistory] = useState<string[]>([]);
  const [histIdx, setHistIdx] = useState<number>(-1);
  const [copied, setCopied] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [busy, setBusy] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const pendingCmdRef = useRef<string | null>(null);
  const lastStderrRef = useRef<string>("");

  const append = (kind: TermEntry["kind"], text: string, code?: number) => {
    setEntries((prev) => [
      ...prev,
      {
        id: `${Date.now()}-${Math.random()}`,
        ts: new Date().toLocaleTimeString([], { hour12: false }),
        kind,
        text,
        code,
      },
    ]);
  };

  useEffect(() => {
    let active = true;
    const ws = new WebSocket(apiConfig.wsCciUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      if (!active) return;
      setWsState("WS_CONNECTED");
    };
    ws.onmessage = (ev) => {
      if (!active) return;
      try {
        const msg = JSON.parse(String(ev.data)) as { type: string; data?: string; code?: number };
        if (msg.type === "stdout" && msg.data) append("stdout", msg.data);
        else if (msg.type === "stderr" && msg.data) {
          lastStderrRef.current += msg.data;
          append("stderr", msg.data);
        } else if (msg.type === "exit") {
          const code = msg.code ?? 0;
          append("exit", `Process exited with code ${code}`, code);
          const pending = pendingCmdRef.current;
          if (pending) {
            recordTask({
              interface: "CCI",
              operation: "CCI Command (WS)",
              target: pending.split(" ").slice(0, 3).join(" "),
              status: code === 0 ? "Completed" : "Failed",
              message: code === 0 ? pending : (lastStderrRef.current.trim() || `exit ${code}`),
            });
            pendingCmdRef.current = null;
            lastStderrRef.current = "";
          }
          setBusy(false);
          void qc.invalidateQueries();
        }
      } catch {
        append("stdout", String(ev.data));
      }
    };
    ws.onerror = () => {
      if (!active) return;
      setWsState("HTTP_FALLBACK");
    };
    ws.onclose = () => {
      if (!active) return;
      setWsState("HTTP_FALLBACK");
    };

    return () => {
      active = false;
      ws.close();
      wsRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [entries]);

  const executeCommand = async (raw: string) => {
    const cmd = raw.trim();
    if (!cmd) return;
    setHistory((prev) => [cmd, ...prev.filter((c) => c !== cmd)].slice(0, 60));
    setHistIdx(-1);
    setCmdInput("");
    append("cmd", cmd);
    setBusy(true);

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      pendingCmdRef.current = cmd;
      lastStderrRef.current = "";
      wsRef.current.send(JSON.stringify({ type: "exec", cmd }));
      return;
    }

    // Real backend HTTP fallback when WebSocket unavailable
    try {
      const res = await traineeApi.post<CciExecResponse>("/api/v1/trainee/cci/exec", { command: cmd });
      if (res.stdout) append("stdout", res.stdout);
      if (res.stderr) append("stderr", res.stderr);
      append("exit", `Process exited with code ${res.exit_code}`, res.exit_code);
      recordTask({
        interface: "CCI",
        operation: "CCI Command (REST)",
        target: cmd.split(" ").slice(0, 3).join(" "),
        status: res.exit_code === 0 ? "Completed" : "Failed",
        message: res.exit_code === 0 ? cmd : res.stderr || `exit ${res.exit_code}`,
      });
      void qc.invalidateQueries();
    } catch (err) {
      const info = toBackendErrorInfo(err);
      append("stderr", `${info.message}\n`);
      append("exit", "Process exited with code 1", 1);
    } finally {
      setBusy(false);
    }
  };

  const handleCopy = async () => {
    const text = entries.map((e) => (e.kind === "cmd" ? `$ ${e.text}` : e.text)).join("\n");
    await navigator.clipboard.writeText(text).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      void executeCommand(cmdInput);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      const next = Math.min(history.length - 1, histIdx + 1);
      if (next >= 0 && history[next]) {
        setHistIdx(next);
        setCmdInput(history[next]);
      }
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      const next = histIdx - 1;
      if (next < 0) {
        setHistIdx(-1);
        setCmdInput("");
      } else {
        setHistIdx(next);
        setCmdInput(history[next]);
      }
    }
  };

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="CCI Command Terminal (HORCM / RAIDCOM)"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"}`, "Tools", "CCI Terminal"]}
        rightSlot={
          <span
            className={`font-mono text-[10px] px-1.5 py-0.5 border rounded-[2px] ${
              wsState === "WS_CONNECTED"
                ? "border-[#6db33f]/70 bg-[#6db33f]/20 text-[#c9f0a8]"
                : "border-[#e5a64a]/70 bg-[#e5a64a]/20 text-[#ffe0a6]"
            }`}
          >
            {wsState === "WS_CONNECTED" ? "LIVE /ws/cci" : wsState === "CONNECTING" ? "CONNECTING..." : "HTTP /cci/exec"}
          </span>
        }
      />

      <div className="flex-1 min-h-0 flex p-2 gap-2 overflow-hidden">
        <div className="flex-1 min-h-0 flex flex-col border border-[#2b2e32] bg-[#0f1114] overflow-hidden">
          {/* Quick Command Ribbon */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#2e3238] bg-[#212428] px-2.5 py-1.5">
            <div className="flex items-center gap-1.5 text-[11px] text-[#e5e8ec] font-mono">
              <Terminal className="size-3.5 text-[#86ca50]" />
              <span className="font-semibold">HORCMINST=0</span>
              <span className="text-[#8e97a3]">| S/N:{overview.data?.serial ?? 900001}</span>
            </div>
            <div className="flex items-center gap-1.5">
              <button type="button" onClick={() => setShowHelp((v) => !v)} className="sn-btn-header text-[10px]">
                <BookOpen className="size-3" /> Command Reference
              </button>
              <button type="button" onClick={() => void handleCopy()} className="sn-btn-header text-[10px]">
                {copied ? <Check className="size-3 text-[#86ca50]" /> : <Copy className="size-3" />}
                {copied ? "Copied" : "Copy"}
              </button>
              <button type="button" onClick={() => setEntries([])} className="sn-btn-header text-[10px]">
                <Trash2 className="size-3" /> Clear
              </button>
            </div>
          </div>

          {/* Quick command chips */}
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-[#26292e] bg-[#181a1e] px-2.5 py-1.5">
            {COMMAND_GROUPS.map((grp) => (
              <div key={grp.label} className="flex flex-wrap items-center gap-1">
                <span className="font-mono text-[9px] uppercase text-[#7f8894] mr-0.5">{grp.label}:</span>
                {grp.cmds.map((c) => (
                  <button
                    key={c}
                    type="button"
                    disabled={busy}
                    onClick={() => void executeCommand(c)}
                    className="border border-[#383d45] bg-[#252930] px-1.5 py-0.5 font-mono text-[10px] text-[#cfd6df] hover:border-[#6db33f] hover:text-white cursor-pointer disabled:opacity-40"
                  >
                    {c}
                  </button>
                ))}
              </div>
            ))}
          </div>

          {/* Output scroll pane */}
          <div
            ref={scrollRef}
            className="flex-1 overflow-y-auto sn-scrollbar-dark p-3 font-mono text-[11.5px] leading-relaxed text-[#e2e7ed] space-y-0.5"
          >
            {entries.length === 0 && (
              <div className="text-[#8e97a3]">
                Ready. All commands execute verbatim against the backend CciAdapter parser. Use ↑ / ↓ for command history.
              </div>
            )}
            {entries.map((entry) => {
              if (entry.kind === "cmd") {
                return (
                  <div key={entry.id} className="pt-1.5 text-[#86ca50] font-semibold">
                    <span className="text-[#69717c] font-normal mr-2">[{entry.ts}]</span>
                    $ {entry.text}
                  </div>
                );
              }
              if (entry.kind === "stderr") {
                return (
                  <pre key={entry.id} className="m-0 whitespace-pre-wrap text-[#f27c7c]">
                    {entry.text}
                  </pre>
                );
              }
              if (entry.kind === "exit") {
                return (
                  <div
                    key={entry.id}
                    className={`text-[10px] pb-1 border-b border-[#1e2126] ${
                      entry.code === 0 ? "text-[#718096]" : "text-[#e07a5f]"
                    }`}
                  >
                    [{entry.text}]
                  </div>
                );
              }
              return (
                <pre key={entry.id} className="m-0 whitespace-pre-wrap text-[#e2e7ed]">
                  {entry.text}
                </pre>
              );
            })}
          </div>

          {/* Command input line */}
          <div className="flex items-center gap-2 border-t border-[#2e3238] bg-[#16191d] px-3 py-2">
            <span className="font-mono font-bold text-[#86ca50]">$</span>
            <input
              type="text"
              value={cmdInput}
              onChange={(e) => setCmdInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Enter HORCM, raidcom, or Brocade command (e.g., raidcom get ldev)..."
              className="flex-1 bg-transparent font-mono text-[12px] text-white placeholder:text-[#656e7a] focus:outline-none"
              autoFocus
            />
            <button
              type="button"
              disabled={busy || !cmdInput.trim()}
              onClick={() => void executeCommand(cmdInput)}
              className="sn-btn sn-btn-primary"
            >
              <Play className="size-3" /> Execute
            </button>
          </div>
        </div>

        {/* Contextual Syntax Help Drawer */}
        {showHelp && (
          <aside className="w-[290px] shrink-0 border border-[#b9bec5] bg-white flex flex-col overflow-hidden">
            <div className="sn-title-bar flex h-6 items-center justify-between px-2.5 text-white text-[11px] font-semibold">
              <span>Supported CCI Syntax</span>
              <button type="button" onClick={() => setShowHelp(false)} className="text-[10px] underline cursor-pointer">
                Hide
              </button>
            </div>
            <div className="p-2.5 overflow-y-auto sn-scrollbar text-[10.5px] font-mono space-y-2.5 text-[#2c3137]">
              <div>
                <div className="font-sans font-semibold text-[11px] text-[#1f5fb8]">Provisioning (raidcom)</div>
                <div>raidcom get ldev</div>
                <div>raidcom get pool</div>
                <div>raidcom add dp_pool -pool_id 1 -pool_name DP_POOL_01</div>
                <div>raidcom add ldev -ldev_id 0x0010 -pool_id 0 -capacity 20G</div>
                <div>raidcom extend ldev -ldev_id 0x0010 -capacity 40G</div>
                <div>raidcom delete ldev -ldev_id 0x0010</div>
              </div>
              <div>
                <div className="font-sans font-semibold text-[11px] text-[#1f5fb8]">Replication (HORCM)</div>
                <div>pairdisplay -g &lt;grp&gt;</div>
                <div>paircreate -g &lt;grp&gt; -d &lt;dev&gt; -vl</div>
                <div>pairsplit -g &lt;grp&gt; -d &lt;dev&gt;</div>
                <div>pairresync -g &lt;grp&gt; -d &lt;dev&gt;</div>
                <div>horctakeover -g &lt;grp&gt; -d &lt;dev&gt;</div>
              </div>
              <div>
                <div className="font-sans font-semibold text-[11px] text-[#1f5fb8]">Journals / Quorums</div>
                <div>raidcom get journal</div>
                <div>raidcom get quorum</div>
                <div>raidcom add journal -journal_id 1 -ldev_id 14</div>
              </div>
              <div>
                <div className="font-sans font-semibold text-[11px] text-[#1f5fb8]">Brocade FOS</div>
                <div>switchshow / fabricshow / zoneshow</div>
                <div>islshow / porterrshow / mapsdb</div>
                <div>fabriclog [--show] [port_id]</div>
              </div>
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}
