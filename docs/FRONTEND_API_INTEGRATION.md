# Frontend API Integration Specification

## 1. Overview
All network communication with the Python backend is coordinated through `@/api/client.ts` and `@/api/queries.ts`.
Direct, uncoordinated `fetch` calls are strictly prohibited in UI views.

## 2. API Namespaces & Contracts

### 2.1 Array REST API (`contracts/array-rest.openapi.json`)
Official Hitachi Configuration Manager REST operations:
- `/v1/objects/storages/{storageDeviceId}/sessions`: Session creation & token issue.
- `/v1/objects/storages/{storageDeviceId}/jobs/{jobId}`: Asynchronous background job query.
- `/v1/objects/storages/{storageDeviceId}/local-copypairs`: ShadowImage pair lifecycle.
- `/v1/objects/storages/{storageDeviceId}/snapshots`: Thin Image snapshot management.
- `/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs`: TrueCopy, UR, and GAD pairs.
- `/v1/objects/storages/{storageDeviceId}/journals`: UR Master/Restore journal pools.
- `/v1/objects/storages/{storageDeviceId}/quorums`: GAD witness quorum disks.

### 2.2 Trainee UI Read Models (`contracts/trainee-ui.openapi.json`)
Consolidated, optimized read models for high-performance dashboard rendering:
- `/api/v1/trainee/overview`: System status, active alerts count, subsystem statuses.
- `/api/v1/trainee/hardware`: Complete hardware component tree, slots, LEDs, FRU flags.
- `/api/v1/trainee/storage`: Dynamic provisioning pools, parity groups, and LDEV list.
- `/api/v1/trainee/ports`: Front-end channel ports, speeds, WWNs.
- `/api/v1/trainee/hosts`: Host groups, host modes, initiator WWNs, and LUN mappings.
- `/api/v1/trainee/host-simulator`: Host HBAs, paths, and active multipath states.
- `/api/v1/trainee/alerts`: Active monitoring alarms and severities.
- `/api/v1/trainee/sims`: Official Hitachi Service Information Message (SIM) audit logs.
- `/api/v1/trainee/users`: Administrative accounts and assigned role policies.
- `/api/v1/trainee/audit`: Security audit log entries.
- `/api/v1/trainee/array-info`: Model, serial, firmware, and licensed program products.

### 2.3 Simulation Control API (`contracts/sim-control.openapi.json`)
Instructor and simulator controls:
- `/sim/v1/clock`: Current simulation virtual time and step counts.
- `/sim/v1/clock/advance`: Deterministic virtual time progression (+Xs).
- `/sim/v1/faults`: Active and scheduled fault injection records.
- `/sim/v1/faults/{faultId}/recover`: Fault clearance and recovery actions.
- `/sim/v1/scenarios`: Emergency disaster-recovery drill catalog.
- `/sim/v1/training/sessions`: Trainee session enrollment, actions, and evaluations.

## 3. Hitachi Structured Error Handling
When a mutation or query fails, the backend returns detailed Hitachi diagnostic fields.
The frontend `BackendError` class captures and exposes:
- `status`: HTTP error status (e.g. 400, 404, 409, 500)
- `errorType`: Hitachi error class (e.g. `EX_CMDRERR`, `EX_INVCMD`, `EX_PERM`)
- `ssb1` / `ssb2`: Hexadecimal Sense Byte codes (e.g. `SSB1=2E10`, `SSB2=0003`)
- `detailCode`: Specific business logic violation (e.g. `PAIR_ALREADY_EXISTS`)
- `resource` / `operation`: Affected object and initiating command

The UI displays these fields inside the `<ErrorPanel />` component without masking them.

## 4. Environment & Mock Mode Configuration
Configuration is managed in `src/api/config.ts`:
- `VITE_API_MODE`: `real` (default) or `mock`.
- `VITE_ARRAY_REST_URL`: Defaults to `http://localhost:8000`.
- `VITE_TRAINEE_UI_URL`: Defaults to `http://localhost:8000`.
- `VITE_SIM_CONTROL_URL`: Defaults to `http://localhost:8000`.
- `VITE_WS_URL`: Defaults to `ws://localhost:8000/ws/events`.
- `VITE_CCI_WS_URL`: Defaults to `ws://localhost:8000/ws/cci`.

In mock mode, all requests are intercepted by `mockServer` which logs `[DEMO / MOCK BACKEND]` and serves contract-aligned mock data. Mock mode is never silently activated.
