# Frontend Requirement & Contract Traceability Matrix

## 1. Traceability Overview
Every screen, subsystem view, and mutation action in the frontend maps directly to an authoritative contract in `/contracts`.

| Subsystem View | Master Prompt Section | Contract Source | Contract Path / Endpoint |
| :--- | :--- | :--- | :--- |
| **Welcome & Initialization** | Section 6, 7 | `sim-control`, `trainee-ui` | `/sim/v1/clock`, `/sim/v1/monitoring/health` |
| **Console Shell & Header** | Section 8, 9 | `sim-control`, `trainee-ui` | `/sim/v1/clock`, `/api/v1/trainee/overview` |
| **Overview Dashboard** | Section 16 | `trainee-ui.openapi.json` | `/api/v1/trainee/overview` |
| **Hardware Explorer (2D/3D)** | Section 17, 18, 19, 20, 21 | `trainee-ui.openapi.json` | `/api/v1/trainee/hardware` |
| **Storage (LDEVs, Pools, PG)** | Section 22, 23 | `trainee-ui.openapi.json` | `/api/v1/trainee/storage` |
| **Ports Topology** | Section 24 | `trainee-ui.openapi.json` | `/api/v1/trainee/ports` |
| **Host Groups & Initiators** | Section 25 | `trainee-ui.openapi.json` | `/api/v1/trainee/hosts` |
| **Host Simulator (Multipath)** | Section 26, 27 | `trainee-ui.openapi.json` | `/api/v1/trainee/host-simulator` |
| **ShadowImage (Local Copy)** | Section 28 | `array-rest.openapi.json` | `/v1/objects/storages/900001/local-copypairs` |
| **Thin Image (Snapshots)** | Section 29 | `array-rest.openapi.json` | `/v1/objects/storages/900001/snapshots` |
| **TrueCopy (Synchronous)** | Section 30, 33 | `array-rest.openapi.json` | `/v1/objects/storages/900001/remote-mirror-copypairs` |
| **Universal Replicator (Async)**| Section 31, 33, 35 | `array-rest.openapi.json` | `.../remote-mirror-copypairs`, `.../journals` |
| **Global-Active Device (GAD)** | Section 32, 33, 36 | `array-rest.openapi.json` | `.../remote-mirror-copypairs`, `.../quorums` |
| **Monitoring & Alarms** | Section 37, 39 | `trainee-ui.openapi.json` | `/api/v1/trainee/monitoring`, `/api/v1/trainee/alerts` |
| **Hitachi SIM Log** | Section 38 | `trainee-ui.openapi.json` | `/api/v1/trainee/sims` |
| **Users & Security Roles** | Section 40 | `trainee-ui.openapi.json` | `/api/v1/trainee/users` |
| **Administrative Audit Trail** | Section 41 | `trainee-ui.openapi.json` | `/api/v1/trainee/audit` |
| **Array Info & Licenses** | Section 42, 43 | `trainee-ui.openapi.json` | `/api/v1/trainee/array-info` |
| **CCI Terminal (xterm.js)** | Section 44, 45 | `cci-terminal.md` | `/ws/cci` (HORCM subprotocol) |
| **Training & Scenarios** | Section 46 | `sim-control.openapi.json` | `/sim/v1/scenarios`, `/sim/v1/training/sessions` |
| **Instructor Faults & Clock** | Section 47, 48, 49 | `sim-control.openapi.json` | `/sim/v1/faults`, `/sim/v1/clock/advance` |
| **Replay & Checkpoints** | Section 50, 51 | `sim-control.openapi.json` | `/sim/v1/snapshots`, `/sim/v1/replay` |
| **WebSocket Event Sync** | Section 14, 15, 52 | `events.md` | `/ws/events` |

## 2. Invariant Traceability Verification
- **No Local State Calculations**: Capacity gauges, concordance rates, multipath states, and pair statuses derive solely from backend fields.
- **GAD Status vs IO Mode**: Handled by separate columns (`status` vs `ioMode`) in `RemoteReplicationView`.
- **UR State Dimensions**: Handled by independent fields (`pairStatus`, `journalStatus`, `mirrorStatus`) in `RemoteReplicationView`.
- **Product-Scoped CTG**: Formatted as `${copyType}:${consistencyGroupId}` across all remote and local pair tables.
- **Instructor Gating**: Instructor navigation items and views are excluded from the trainee console when instructor mode is inactive.
- **No-Invention Compliance**: Missing data renders `NOT PROVIDED BY BACKEND` or `UNKNOWN` without defaulting to 0 or NORMAL.
