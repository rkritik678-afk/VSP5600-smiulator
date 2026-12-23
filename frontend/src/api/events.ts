import type { QueryClient } from "@tanstack/react-query";
import { apiConfig } from "./config";
import type { WsConnectionStatus, WsEventEnvelope } from "./types";

type StatusListener = (status: WsConnectionStatus) => void;
type EventListener = (event: WsEventEnvelope) => void;

class EventRouter {
  private ws: WebSocket | null = null;
  private qc: QueryClient | null = null;
  private status: WsConnectionStatus = "DISCONNECTED";
  private statusListeners = new Set<StatusListener>();
  private eventListeners = new Set<EventListener>();
  private eventBuffer: WsEventEnvelope[] = [];
  private reconnectTimer: number | null = null;
  private attempts = 0;
  private destroyed = false;

  public init(queryClient: QueryClient) {
    this.qc = queryClient;
    this.destroyed = false;
    if (!this.ws || this.ws.readyState === WebSocket.CLOSED) {
      this.connect();
    }
  }

  public getStatus(): WsConnectionStatus {
    return this.status;
  }

  public getRecentEvents(): WsEventEnvelope[] {
    return this.eventBuffer;
  }

  public subscribeStatus(listener: StatusListener): () => void {
    this.statusListeners.add(listener);
    listener(this.status);
    return () => this.statusListeners.delete(listener);
  }

  public subscribeEvents(listener: EventListener): () => void {
    this.eventListeners.add(listener);
    return () => this.eventListeners.delete(listener);
  }

  private setStatus(next: WsConnectionStatus) {
    if (this.status === next) return;
    this.status = next;
    this.statusListeners.forEach((l) => l(next));
  }

  private connect() {
    if (this.destroyed || typeof window === "undefined") return;
    this.setStatus("CONNECTING");

    try {
      const ws = new WebSocket(apiConfig.wsEventsUrl);
      this.ws = ws;

      ws.onopen = () => {
        this.attempts = 0;
        if (this.reconnectTimer !== null) {
          window.clearTimeout(this.reconnectTimer);
          this.reconnectTimer = null;
        }
        this.setStatus("RESYNCHRONIZING");
        if (this.qc) {
          void this.qc.invalidateQueries();
        }
        window.setTimeout(() => {
          if (this.ws === ws && ws.readyState === WebSocket.OPEN) {
            this.setStatus("CONNECTED");
          }
        }, 250);
      };

      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(String(ev.data)) as WsEventEnvelope;
          if (msg.version !== undefined && msg.version !== 1) {
            this.setStatus("VERSION_MISMATCH");
            return;
          }
          if (msg.event_type) {
            this.eventBuffer = [msg, ...this.eventBuffer].slice(0, 100);
            this.eventListeners.forEach((l) => l(msg));
            this.invalidateForTopic(msg.topic);
          }
        } catch {
          // ignore non-JSON heartbeat
        }
      };

      ws.onclose = () => {
        if (this.ws === ws) this.ws = null;
        this.setStatus("DISCONNECTED");
        this.scheduleReconnect();
      };

      ws.onerror = () => {
        this.setStatus("DISCONNECTED");
      };
    } catch {
      this.setStatus("DISCONNECTED");
      this.scheduleReconnect();
    }
  }

  private scheduleReconnect() {
    if (this.destroyed || this.reconnectTimer !== null) return;
    this.attempts += 1;
    const delay = Math.min(1000 * Math.pow(1.6, this.attempts), 10000);
    this.reconnectTimer = window.setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, delay);
  }

  private invalidateForTopic(topic: string) {
    if (!this.qc) return;
    // Always keep event/alert/monitoring KPIs synchronized on any live event
    void this.qc.invalidateQueries({ queryKey: ["trainee", "sims"] });
    void this.qc.invalidateQueries({ queryKey: ["trainee", "alerts"] });
    void this.qc.invalidateQueries({ queryKey: ["trainee", "monitoring"] });
    switch (topic) {
      case "hardware":
        void this.qc.invalidateQueries({ queryKey: ["trainee", "hardware"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "overview"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "audit"] });
        break;
      case "storage":
        void this.qc.invalidateQueries({ queryKey: ["trainee", "storage"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "uvm"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "migrations"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "overview"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "audit"] });
        break;
      case "connectivity":
        void this.qc.invalidateQueries({ queryKey: ["trainee", "ports"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "hosts"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "uvm"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "migrations"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "host-simulator"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "overview"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "audit"] });
        break;
      case "replication":
        void this.qc.invalidateQueries({ queryKey: ["replication"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "overview"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "audit"] });
        break;
      case "faults":
        void this.qc.invalidateQueries({ queryKey: ["sim", "faults"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "hardware"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "overview"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "audit"] });
        break;
      case "monitoring":
        break;
      case "simulation":
        void this.qc.invalidateQueries({ queryKey: ["sim", "clock"] });
        void this.qc.invalidateQueries({ queryKey: ["trainee", "performance"] });
        break;
      case "training":
        void this.qc.invalidateQueries({ queryKey: ["sim", "training"] });
        void this.qc.invalidateQueries({ queryKey: ["sim", "scenarios"] });
        break;
      default:
        void this.qc.invalidateQueries();
    }
  }

  public forceReconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.attempts = 0;
    this.connect();
  }

  public destroy() {
    this.destroyed = true;
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}

export const eventRouter = new EventRouter();
