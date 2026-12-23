# Frontend WebSocket Event Architecture

## 1. Principles
1. **Events are NOT a Second Source of Truth**: Events never update client-side domain state directly with optimistic assumptions.
2. **Event-to-Refetch Pattern**: Upon receiving an event notification, the event router identifies affected read models, invalidates the associated TanStack Query keys, and triggers an authoritative refetch from the backend.
3. **Cross-View Convergence**: Actions performed in the CCI Terminal, via REST mutations, or through instructor fault injections propagate universally to the Dashboard, Storage, Replication, Hardware, and Host views.

```
MUTATION (CCI CLI, REST API, or Instructor Fault)
                      │
                      ▼
            BACKEND STATE MUTATION
                      │
                      ▼
           EVENT BUS (/ws/events)
                      │
                      ▼
        FRONTEND EVENT ROUTER (eventRouter)
                      │
                      ▼
     TANSTACK QUERY INVALIDATION (queryKeys)
                      │
                      ▼
      AUTHORITATIVE READ MODEL REFETCH
                      │
                      ▼
           UI RENDERS LATEST STATE
```

## 2. Event Envelope & Versioning
Events arrive as JSON envelopes:
```json
{
  "version": 1,
  "topic": "storage",
  "event_type": "storage.ldev_mutated",
  "timestamp": 1728345600.0,
  "payload": {
    "ldev_id": 0,
    "status": "NML",
    "operation": "CREATE"
  }
}
```
If the received `version !== 1`, the event router flags a `VERSION_MISMATCH` state and renders `PROTOCOL VERSION MISMATCH — RELOAD REQUIRED` per Section 58.

## 3. Topic to Query Invalidation Mapping
| Event Topic | Invalidated Query Keys | Views Auto-Updated |
| :--- | :--- | :--- |
| `hardware` | `['trainee', 'hardware']`, `['sim', 'health']` | Hardware (2D/3D), Monitoring, Overview |
| `storage` | `['trainee', 'storage']`, `['storage']` | Storage (LDEVs, Pools, Parity Groups), Overview |
| `replication` | `['trainee', 'replication']`, `['replication']` | ShadowImage, Thin Image, TC, UR, GAD, Overview |
| `connectivity` | `['trainee', 'ports']`, `['trainee', 'hosts']` | Ports, Host Groups, Host Simulator |
| `faults` | `['sim', 'faults']`, `['sim', 'health']` | Faults, Hardware, Monitoring, Overview |
| `monitoring` | `['trainee', 'alerts']`, `['trainee', 'sims']` | Monitoring, SIM Log, Overview |
| `simulation` | `['sim', 'clock']` | Top Header, Replay, Overview |
| `training` | `['sim', 'training']` | Training Sessions, Evaluation Score |

## 4. Reconnection & Resynchronization Lifecycle
1. **Connection Loss**: When the socket closes, status transitions to `DISCONNECTED`. The UI flags cached data as `STALE — BACKEND DISCONNECTED`.
2. **Exponential Backoff**: Automatic reconnection retries are scheduled with increasing delays (1.5s, 3s, 5s, capped at 10s).
3. **Resynchronization**: Upon successful socket re-establishment:
   - Status changes to `RESYNCHRONIZING`.
   - `queryClient.invalidateQueries()` forces a full background revalidation of all active queries.
   - Status transitions to `CONNECTED` (`SYNCHRONIZED`).
