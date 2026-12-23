import { apiConfig } from "./config";
import type { BackendErrorInfo } from "./types";

export class BackendError extends Error {
  public readonly details: BackendErrorInfo;

  constructor(details: BackendErrorInfo) {
    const parts = [
      `HTTP ${details.status}`,
      details.errorType ? `[${details.errorType}]` : "",
      details.ssb1 ? `SSB1=${details.ssb1}` : "",
      details.ssb2 ? `SSB2=${details.ssb2}` : "",
      details.message,
    ].filter(Boolean);
    super(parts.join(" "));
    this.name = "BackendError";
    this.details = details;
  }
}

let sessionToken: string | null = null;

export function setSessionToken(token: string | null) {
  sessionToken = token;
}

export function getSessionToken(): string | null {
  return sessionToken;
}

function extractMessageFromJson(json: Record<string, unknown>, fallback: string): string {
  if (typeof json.message === "string" && json.message) return json.message;
  if (typeof json.error === "string" && json.error) return json.error;
  if (typeof json.detail === "string" && json.detail) return json.detail;
  if (json.detail && typeof json.detail === "object") {
    const d = json.detail as Record<string, unknown>;
    if (typeof d.message === "string" && d.message) return d.message;
    if (typeof d.error === "string" && d.error) return d.error;
    return JSON.stringify(d);
  }
  return fallback;
}

export async function apiRequest<T>(
  baseUrl: string,
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const cleanBase = baseUrl.replace(/\/$/, "");
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${cleanBase}${cleanPath}`;

  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body && typeof options.body === "string") {
    headers.set("Content-Type", "application/json");
  }
  if (sessionToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${sessionToken}`);
  }

  const res = await fetch(url, { ...options, headers });

  if (!res.ok) {
    const info: BackendErrorInfo = {
      status: res.status,
      message: res.statusText || `Request failed (${res.status})`,
    };
    const text = await res.text().catch(() => "");
    if (text) {
      info.rawBody = text;
      try {
        const parsed = JSON.parse(text) as Record<string, unknown>;
        const detail =
          parsed.detail && typeof parsed.detail === "object"
            ? (parsed.detail as Record<string, unknown>)
            : parsed;
        info.message = extractMessageFromJson(parsed, info.message);
        info.errorType = (detail.errorType || detail.error_type || detail.code || parsed.code) as
          | string
          | undefined;
        info.ssb1 = (detail.ssb1 || detail.SSB1 || parsed.ssb1) as string | undefined;
        info.ssb2 = (detail.ssb2 || detail.SSB2 || parsed.ssb2) as string | undefined;
        info.detailCode = (detail.detailCode || detail.detail_code || parsed.detailCode) as
          | string
          | undefined;
        info.resource = (detail.resource || detail.affectedResource || parsed.resource) as
          | string
          | undefined;
        info.operation = (detail.operation || parsed.operation) as string | undefined;
      } catch {
        info.message = text;
      }
    }
    throw new BackendError(info);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const traineeApi = {
  get: <T>(path: string) => apiRequest<T>(apiConfig.traineeUiUrl, path, { method: "GET" }),
  post: <T>(path: string, body?: unknown) =>
    apiRequest<T>(apiConfig.traineeUiUrl, path, {
      method: "POST",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  put: <T>(path: string, body?: unknown) =>
    apiRequest<T>(apiConfig.traineeUiUrl, path, {
      method: "PUT",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string) => apiRequest<T>(apiConfig.traineeUiUrl, path, { method: "DELETE" }),
};

export const arrayRestApi = {
  get: <T>(path: string) => apiRequest<T>(apiConfig.arrayRestUrl, path, { method: "GET" }),
  post: <T>(path: string, body?: unknown) =>
    apiRequest<T>(apiConfig.arrayRestUrl, path, {
      method: "POST",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  patch: <T>(path: string, body?: unknown) =>
    apiRequest<T>(apiConfig.arrayRestUrl, path, {
      method: "PATCH",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string) => apiRequest<T>(apiConfig.arrayRestUrl, path, { method: "DELETE" }),
};

export const simApi = {
  get: <T>(path: string) => apiRequest<T>(apiConfig.simControlUrl, path, { method: "GET" }),
  post: <T>(path: string, body?: unknown) =>
    apiRequest<T>(apiConfig.simControlUrl, path, {
      method: "POST",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string) => apiRequest<T>(apiConfig.simControlUrl, path, { method: "DELETE" }),
};
