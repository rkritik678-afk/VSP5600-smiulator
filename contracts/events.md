# WebSocket Events Protocol Contract

## 1. Overview
The VSP 5600 Simulator provides a push notification WebSocket endpoint (`/ws/events`) to notify connected frontend clients of authoritative state changes.
WebSocket events are **NOT** a second source of truth. They notify the frontend to invalidate queries and refetch authoritative read models.

## 2. Connection Specification
- **Path**: `/ws/events`
- **Protocol**: `ws://` or `wss://`
- **Format**: JSON payloads
- **Protocol Version**: `1`

## 3. Message Envelope
Every WebSocket message conforms to:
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

## 4. Event Topics and Query Invalidation Mapping
| Topic | Event Type | Triggering Action | Query Keys to Invalidate |
| :--- | :--- | :--- | :--- |
| `hardware` | `hardware.state_changed` | FRU insert/remove, drive fail | `['hardware']`, `['sim', 'health']` |
| `storage` | `storage.ldev_mutated` | LDEV create, format, delete | `['storage']`, `['ldevs']`, `['pools']` |
| `storage` | `storage.pool_mutated` | Pool expansion, threshold trip | `['storage']`, `['pools']` |
| `replication`| `replication.pair_mutated` | SI/TI/TC/UR/GAD split, resync | `['replication']`, `['replication', 'shadowimage']`, `['replication', 'remote']` |
| `connectivity`| `connectivity.path_changed` | Port online/offline, path fail | `['ports']`, `['hosts']`, `['host-simulator']` |
| `faults` | `fault.lifecycle_changed` | Fault injected, recovered, cleared | `['sim', 'faults']`, `['sim', 'health']`, `['hardware']` |
| `monitoring` | `monitoring.alert_generated`| Warning/error threshold, SIM event| `['sim', 'alerts']`, `['sim', 'health']` |
| `simulation` | `clock.ticked` | Simulation time advanced | `['sim', 'clock']` |
| `training` | `training.score_updated` | Objective met, drill completed | `['sim', 'training']` |

## 5. Reconnection & Resynchronization Workflow
1. **Disconnected State**:
   - Connection closed or error detected.
   - Frontend displays: `BACKEND CONNECTION LOST` / `STALE — BACKEND DISCONNECTED`.
2. **Backoff Reconnection**:
   - Automatic exponential backoff retries (1s, 2s, 5s, 10s).
3. **Resynchronization**:
   - On connection open, frontend renders `CONNECTION RESTORED - RESYNCHRONIZING...`.
   - Invalidate all cached TanStack queries and refetch active views.
   - Transition state to `SYNCHRONIZED` / `CONNECTED`.
4. **Version Negotiation**:
   - If server payload `version !== 1`, render `PROTOCOL VERSION MISMATCH - RELOAD REQUIRED`.
