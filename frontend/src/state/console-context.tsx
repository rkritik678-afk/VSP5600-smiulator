import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { BackendError } from "@/api/client";
import type { ConsoleTaskEntry, BackendErrorInfo } from "@/api/types";
import { nowTimeLabel } from "@/lib/format";

export type NavPageId =
  | "overview"
  | "tasks"
  | "hardware"
  | "parity-groups"
  | "ldevs"
  | "pools"
  | "resource-groups"
  | "san"
  | "external-storage"
  | "volume-migration"
  | "local-replication"
  | "remote-replication"
  | "journals-quorums"
  | "monitoring"
  | "alerts"
  | "sims"
  | "performance"
  | "snapshots-replay"
  | "training"
  | "faults"
  | "cci-terminal"
  | "users-audit"
  | "diagnostics";

export interface ToastNotice {
  id: string;
  tone: "success" | "error" | "info" | "warning";
  title: string;
  message: string;
}

interface ConsoleContextValue {
  page: NavPageId;
  navigate: (next: NavPageId, opts?: { poolId?: number; subTab?: string }) => void;
  goBack: () => void;
  goForward: () => void;
  canGoBack: boolean;
  canGoForward: boolean;
  instructorMode: boolean;
  setInstructorMode: (on: boolean) => void;
  selectedPoolFilter: number | null;
  setSelectedPoolFilter: (id: number | null) => void;
  subTabHint: string | null;
  consumeSubTabHint: () => string | null;
  tasks: ConsoleTaskEntry[];
  recordTask: (entry: Omit<ConsoleTaskEntry, "id" | "timestamp">) => ConsoleTaskEntry;
  toasts: ToastNotice[];
  pushToast: (tone: ToastNotice["tone"], title: string, message: string) => void;
  dismissToast: (id: string) => void;
  triggerAction: string | null;
  requestQuickAction: (action: string) => void;
  clearQuickAction: () => void;
  operationLocked: boolean;
  setOperationLocked: (locked: boolean) => void;
  lastError: BackendErrorInfo | null;
  setLastError: (err: BackendErrorInfo | null) => void;
  helpOpen: boolean;
  setHelpOpen: (open: boolean) => void;
}

const ConsoleContext = createContext<ConsoleContextValue | null>(null);

export function ConsoleProvider({ children }: { children: ReactNode }) {
  const [history, setHistory] = useState<NavPageId[]>(["overview"]);
  const [historyIndex, setHistoryIndex] = useState(0);
  const [instructorMode, setInstructorModeState] = useState(false);
  const [selectedPoolFilter, setSelectedPoolFilter] = useState<number | null>(null);
  const [subTabHint, setSubTabHint] = useState<string | null>(null);
  const [tasks, setTasks] = useState<ConsoleTaskEntry[]>([]);
  const [toasts, setToasts] = useState<ToastNotice[]>([]);
  const [triggerAction, setTriggerAction] = useState<string | null>(null);
  const [operationLocked, setOperationLocked] = useState(false);
  const [lastError, setLastError] = useState<BackendErrorInfo | null>(null);
  const [helpOpen, setHelpOpen] = useState(false);

  const page = history[historyIndex] ?? "overview";

  const navigate = useCallback(
    (next: NavPageId, opts?: { poolId?: number; subTab?: string }) => {
      if (opts?.poolId !== undefined) {
        setSelectedPoolFilter(opts.poolId);
      } else if (next !== "pools" && next !== "ldevs") {
        setSelectedPoolFilter(null);
      }
      if (opts?.subTab) {
        setSubTabHint(opts.subTab);
      }
      setHistory((prev) => {
        const sliced = prev.slice(0, historyIndex + 1);
        if (sliced[sliced.length - 1] === next) return sliced;
        return [...sliced, next];
      });
      setHistoryIndex((idx) => {
        if (history[idx] === next) return idx;
        return idx + 1;
      });
    },
    [history, historyIndex]
  );

  const goBack = useCallback(() => {
    setHistoryIndex((idx) => Math.max(0, idx - 1));
  }, []);

  const goForward = useCallback(() => {
    setHistoryIndex((idx) => Math.min(history.length - 1, idx + 1));
  }, [history.length]);

  const setInstructorMode = useCallback(
    (on: boolean) => {
      setInstructorModeState(on);
      if (!on && page === "faults") {
        navigate("overview");
      }
    },
    [page, navigate]
  );

  const consumeSubTabHint = useCallback(() => {
    const val = subTabHint;
    if (val) setSubTabHint(null);
    return val;
  }, [subTabHint]);

  const recordTask = useCallback((entry: Omit<ConsoleTaskEntry, "id" | "timestamp">) => {
    const full: ConsoleTaskEntry = {
      ...entry,
      id: `TSK-${Date.now().toString(36).toUpperCase()}-${Math.floor(Math.random() * 999)}`,
      timestamp: nowTimeLabel(),
    };
    setTasks((prev) => [full, ...prev].slice(0, 150));
    if (entry.error) setLastError(entry.error);
    return full;
  }, []);

  const pushToast = useCallback((tone: ToastNotice["tone"], title: string, message: string) => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, tone, title, message }].slice(-4));
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, tone === "error" ? 6500 : 4000);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const requestQuickAction = useCallback((action: string) => {
    setTriggerAction(action);
  }, []);

  const clearQuickAction = useCallback(() => {
    setTriggerAction(null);
  }, []);

  const value = useMemo<ConsoleContextValue>(
    () => ({
      page,
      navigate,
      goBack,
      goForward,
      canGoBack: historyIndex > 0,
      canGoForward: historyIndex < history.length - 1,
      instructorMode,
      setInstructorMode,
      selectedPoolFilter,
      setSelectedPoolFilter,
      subTabHint,
      consumeSubTabHint,
      tasks,
      recordTask,
      toasts,
      pushToast,
      dismissToast,
      triggerAction,
      requestQuickAction,
      clearQuickAction,
      operationLocked,
      setOperationLocked,
      lastError,
      setLastError,
      helpOpen,
      setHelpOpen,
    }),
    [
      page,
      navigate,
      goBack,
      goForward,
      historyIndex,
      history.length,
      instructorMode,
      setInstructorMode,
      selectedPoolFilter,
      subTabHint,
      consumeSubTabHint,
      tasks,
      recordTask,
      toasts,
      pushToast,
      dismissToast,
      triggerAction,
      requestQuickAction,
      clearQuickAction,
      operationLocked,
      lastError,
      helpOpen,
    ]
  );

  return <ConsoleContext.Provider value={value}>{children}</ConsoleContext.Provider>;
}

export function useConsole() {
  const ctx = useContext(ConsoleContext);
  if (!ctx) throw new Error("useConsole must be used inside ConsoleProvider");
  return ctx;
}

export function toBackendErrorInfo(err: unknown): BackendErrorInfo {
  if (err instanceof BackendError) return err.details;
  if (err instanceof Error) {
    return { status: 0, message: err.message };
  }
  return { status: 0, message: String(err) };
}
