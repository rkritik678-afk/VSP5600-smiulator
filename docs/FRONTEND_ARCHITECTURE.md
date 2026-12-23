# Frontend Architecture Specification

## 1. Architectural Philosophy
The Hitachi Virtual Storage Platform 5600 / VSP 5600H Deep Behavioral Simulator frontend is built on a **Backend-First, Presentation-Only Architecture**.

The Python backend is the **sole source of truth**. It owns all authoritative state, business logic, microcode transitions, RAID allocations, replication pairs, fault injection lifecycles, and training evaluation.
The frontend **never calculates or fabricates simulator state**. It functions as an enterprise storage administration console rendering authoritative read models and dispatching mutations to documented backend endpoints.

```
USER INTERACTION
       │
       ▼
REACT FRONTEND (Vite / TanStack Start / Tailwind CSS)
       │
       ▼
CENTRALIZED API CLIENT & WEBSOCKET EVENT ROUTER
       │
       ├──► REST: /v1/objects/storages/900001/... (array-rest.openapi.json)
       ├──► REST: /api/v1/trainee/...            (trainee-ui.openapi.json)
       ├──► REST: /sim/v1/...                    (sim-control.openapi.json)
       ├──► WS:   /ws/events                     (events.md)
       └──► WS:   /ws/cci                        (cci-terminal.md)
       │
       ▼
PYTHON BACKEND / CANONICAL STATE TREE
```

## 2. Directory Structure
```
frontend/
├── src/
│   ├── api/
│   │   ├── config.ts               # Base URLs, environment derivation, mock flag
│   │   ├── client.ts               # HTTP client with token injection & SSB error parsing
│   │   ├── queries.ts              # Resource-scoped TanStack Query hooks
│   │   ├── types/
│   │   │   ├── array-rest.ts       # Documented array REST types
│   │   │   ├── trainee-ui.ts       # Trainee UI read models
│   │   │   ├── sim-control.ts      # Simulation controls & fault injection
│   │   │   ├── events.ts           # WebSocket event envelope
│   │   │   └── cci.ts              # CCI WebSocket protocol
│   │   ├── events/
│   │   │   └── event-router.ts     # WS event-to-refetch router
│   │   ├── cci/
│   │   │   └── cci-client.ts       # WS client for xterm.js
│   │   └── mock/
│   │       ├── mock-data.ts        # Contract-aligned fallback datasets
│   │       └── mock-server.ts      # Explicit development mock server
│   ├── components/
│   │   ├── enterprise/             # Reusable enterprise UI system
│   │   │   ├── status-badge.tsx    # Text+indicator status badge
│   │   │   ├── data-table.tsx      # Paginated, sortable compact data table
│   │   │   ├── error-panel.tsx     # Structured Hitachi SSB1/SSB2 error viewer
│   │   │   ├── state-views.tsx     # Loading, Empty, Unknown, Disconnected
│   │   │   └── confirmation-dialog.tsx # Destructive action confirmation modal
│   │   ├── hardware/
│   │   │   ├── hardware-2d.tsx     # 2D chassis, node, and drive enclosure view
│   │   │   └── hardware-3d.tsx     # Three.js 3D chassis view with raycasting
│   │   └── subsystems/             # Subsystem view components
│   │       ├── overview-view.tsx
│   │       ├── hardware-view.tsx
│   │       ├── storage-view.tsx
│   │       ├── ports-view.tsx
│   │       ├── hosts-view.tsx
│   │       ├── shadowimage-view.tsx
│   │       ├── thinimage-view.tsx
│   │       ├── remote-replication-view.tsx
│   │       ├── monitoring-view.tsx
│   │       ├── faults-view.tsx
│   │       ├── replay-view.tsx
│   │       ├── training-view.tsx
│   │       ├── cci-terminal-view.tsx
│   │       └── users-audit-view.tsx
│   ├── routes/
│   │   ├── __root.tsx              # Root shell with query client & styles
│   │   └── index.tsx               # Welcome screen & Console Shell
│   └── test/                       # Vitest unit & contract validation tests
```

## 3. Subsystem Categorization & Navigation
The application organizes 16 storage administration domains across 7 categories:
1. **OVERVIEW**: System health summary, capacity totals, live clock, subsystem matrix.
2. **SYSTEM**: Hardware Explorer (2D/3D), Storage (LDEVs, Pools, Parity Groups), Ports, Hosts.
3. **REPLICATION**: ShadowImage (SI), Thin Image (TI), TrueCopy (TC), Universal Replicator (UR), Global-Active Device (GAD).
4. **OPERATIONS**: Monitoring & SIM Log, Snapshots, Replay Timeline.
5. **TRAINING**: Scenario Library, Disaster-recovery Drills, Trainee Scoring.
6. **TOOLS**: CCI Terminal (xterm.js), Users & Security Audit Trail.
7. **INSTRUCTOR**: Fault Injection, Simulation Clock. **Completely excluded from trainee UI** unless instructor mode is active.

## 4. Hardware Visualization (2D + 3D)
- **2D View**: Authoritative primary visualization of controller nodes, drive boxes, bay occupancy grids, status LEDs, and FRU replacement triggers.
- **3D View**: Three.js rendering of the dual-chassis rack enclosure with perspective camera, raycaster selection, and automatic fallback to 2D for low-end hardware.
- Both 2D and 3D views consume the **identical** `traineeUiApi.getHardwareTree()` read model. Neither view invents physical inventory.
