export interface ApiConfig {
  arrayRestUrl: string;
  traineeUiUrl: string;
  simControlUrl: string;
  wsEventsUrl: string;
  wsCciUrl: string;
  storageDeviceId: string;
}

function getRuntimeBase(): string {
  if (typeof window !== "undefined") {
    const custom = (window as unknown as Record<string, unknown>).__VSP_API_URL;
    if (typeof custom === "string" && custom.trim()) return custom.replace(/\/$/, "");
    // Use same-origin so Vite dev proxy (port 8080) and Nginx (port 80) both route seamlessly.
    return "";
  }
  return "http://127.0.0.1:8000";
}

export function getWsUrl(path: string): string {
  if (typeof window !== "undefined") {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${proto}//${window.location.host}${path}`;
  }
  return `ws://127.0.0.1:8000${path}`;
}

export function getApiBaseUrl(): string {
  return getRuntimeBase();
}

const env = import.meta.env ?? {};

export const apiConfig: ApiConfig = {
  arrayRestUrl: (env.VITE_ARRAY_REST_URL as string) || getRuntimeBase(),
  traineeUiUrl: (env.VITE_TRAINEE_UI_URL as string) || getRuntimeBase(),
  simControlUrl: (env.VITE_SIM_CONTROL_URL as string) || getRuntimeBase(),
  wsEventsUrl: (env.VITE_WS_URL as string) || getWsUrl("/ws/events"),
  wsCciUrl: (env.VITE_CCI_WS_URL as string) || getWsUrl("/ws/cci"),
  storageDeviceId: (env.VITE_STORAGE_DEVICE_ID as string) || "900001",
};
