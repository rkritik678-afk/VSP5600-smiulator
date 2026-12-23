export function formatBytes(bytes?: number | null, decimals = 2): string {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) return "—";
  const num = Number(bytes);
  if (num <= 0) return "0.00 B";
  const units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"];
  const idx = Math.min(Math.floor(Math.log(num) / Math.log(1024)), units.length - 1);
  return `${(num / Math.pow(1024, idx)).toFixed(decimals)} ${units[idx]}`;
}

export function formatBytesCompact(bytes?: number | null): string {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) return "—";
  const num = Number(bytes);
  if (num <= 0) return "0 B";
  const units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"];
  const idx = Math.min(Math.floor(Math.log(num) / Math.log(1024)), units.length - 1);
  const val = num / Math.pow(1024, idx);
  return `${val >= 100 ? val.toFixed(1) : val.toFixed(2)} ${units[idx]}`;
}

export function formatLdevSn(id?: number | string | null): string {
  if (id === null || id === undefined || id === "") return "—";
  const num =
    typeof id === "string"
      ? id.toLowerCase().startsWith("0x")
        ? parseInt(id, 16)
        : Number(id.replace(/:/g, ""))
      : Number(id);
  if (Number.isNaN(num)) return String(id);
  const hex = num.toString(16).toUpperCase().padStart(6, "0");
  return `${hex.slice(0, 2)}:${hex.slice(2, 4)}:${hex.slice(4, 6)}`;
}

export function formatLdevHex(id?: number | string | null): string {
  if (id === null || id === undefined || id === "") return "—";
  const num =
    typeof id === "string"
      ? id.toLowerCase().startsWith("0x")
        ? parseInt(id, 16)
        : Number(id)
      : Number(id);
  if (Number.isNaN(num)) return String(id);
  return `0x${num.toString(16).toUpperCase().padStart(4, "0")}`;
}

export function formatSimTime(seconds?: number | null): string {
  if (seconds === null || seconds === undefined || Number.isNaN(Number(seconds))) return "T+00:00:00";
  const val = Number(seconds);
  // Backend SimulationClock uses Unix epoch timestamps (e.g. 1700000000.0)
  if (val >= 1_000_000_000) {
    const d = new Date(val * 1000);
    const yyyy = d.getUTCFullYear();
    const mm = String(d.getUTCMonth() + 1).padStart(2, "0");
    const dd = String(d.getUTCDate()).padStart(2, "0");
    const hh = String(d.getUTCHours()).padStart(2, "0");
    const mi = String(d.getUTCMinutes()).padStart(2, "0");
    const ss = String(d.getUTCSeconds()).padStart(2, "0");
    return `${yyyy}-${mm}-${dd} ${hh}:${mi}:${ss} UTC`;
  }
  const total = Math.max(0, Math.floor(val));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return `T+${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export function formatWwn(wwn?: string | null): string {
  if (!wwn) return "—";
  const clean = wwn.replace(/[^a-fA-F0-9]/g, "").toLowerCase();
  if (clean.length === 16) {
    return clean.match(/.{1,2}/g)?.join(":") ?? wwn;
  }
  return wwn;
}

export type StatusTone = "normal" | "warning" | "critical" | "offline" | "info" | "neutral";

export function classifyStatus(status?: string | null): StatusTone {
  if (!status) return "neutral";
  const s = status.toUpperCase();
  if (
    [
      "NORMAL",
      "NML",
      "HEALTHY",
      "ONLINE",
      "PAIR",
      "ACTIVE",
      "COMPLETED",
      "CONNECTED",
      "ACTIVE_OPTIMIZED",
      "FULLY_AVAILABLE",
      "PJNN",
      "SJNN",
      "CLEARED",
      "RESTORED",
      "LOGGED IN",
    ].includes(s)
  ) {
    return "normal";
  }
  if (
    [
      "WARNING",
      "DEGRADED",
      "PSUS",
      "SSUS",
      "SSWS",
      "REBUILDING",
      "SCHEDULED",
      "ARMED",
      "RECOVERING",
      "MODERATE",
      "ACTIVE_NON_OPTIMIZED",
      "RESYNCHRONIZING",
      "IN_PROGRESS",
      "IN PROGRESS",
      "RUNNING",
      "PENDING",
    ].includes(s)
  ) {
    return "warning";
  }
  if (
    [
      "CRITICAL",
      "FAILED",
      "BLOCKED",
      "BLK",
      "DEPLETED",
      "PSUE",
      "PFUL",
      "PFUS",
      "ERROR",
      "HALTED",
      "COMM_LOST",
      "ACUTE",
      "SERIOUS",
      "ALL_PATHS_DOWN",
      "DISCONNECTED",
      "BLOCKADE",
      "DESTAGE FAILED",
      "DENIED",
    ].includes(s)
  ) {
    return "critical";
  }
  if (["OFFLINE", "LINK_DOWN", "UNINSTALLED", "NOT_INSTALLED", "DISABLED", "NO_PATHS", "DISCONNECT", "LOGGED OUT"].includes(s)) {
    return "offline";
  }
  if (["COPY", "CONNECTING", "INFO"].includes(s)) {
    return "info";
  }
  return "neutral";
}

export function statusColorClass(tone: StatusTone): string {
  switch (tone) {
    case "normal":
      return "text-[#2d6e35]";
    case "warning":
      return "text-[#a14a08]";
    case "critical":
      return "text-[#a81c1c]";
    case "info":
      return "text-[#1d5fb8]";
    case "offline":
      return "text-[#5f6670]";
    default:
      return "text-[#4b5563]";
  }
}

export function statusDotClass(tone: StatusTone): string {
  switch (tone) {
    case "normal":
      return "bg-[#49a338] border-[#2f7521]";
    case "warning":
      return "bg-[#e58e1a] border-[#a86208]";
    case "critical":
      return "bg-[#d62c2c] border-[#8c1515]";
    case "info":
      return "bg-[#2b75db] border-[#194c94]";
    case "offline":
      return "bg-[#8d949e] border-[#5f656e]";
    default:
      return "bg-[#b0b7c0] border-[#78808a]";
  }
}

export function nowTimeLabel(): string {
  const d = new Date();
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
