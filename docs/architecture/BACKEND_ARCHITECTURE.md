# VSP 5600 / VSP 5600H Behavioral Training Simulator
# Phase 2: Authoritative Backend Architecture & State Engine Specification

**Document Identifier**: `ARCH-VSP5600-001`  
**Version**: `2.0.0-PROPOSED`  
**Target Platform**: Hitachi Virtual Storage Platform 5600 / 5600H (VSP 5000 Series)  
**System Scope**: Single Authoritative Backend Simulation Engine (Modular Monolith)  
**Documentation Baseline**: Pinned Official Hitachi Vantara Documentation Set (`docs/VERSION.md`, `docs/SOURCES.md`)  
**Status**: APPROVED ARCHITECTURAL SPECIFICATION FOR PHASE 2 PLANNING

---

## 1. Executive Summary & Reality Boundary

### 1.1 Project Objective
The objective of this project is to build an authoritative, deterministic, behavioral training simulator for the Hitachi Virtual Storage Platform 5600 and 5600H storage systems. The simulator reproduces documented administration workflows, state-machine transitions, protocol interactions, documented limits, documented monitoring/SIM behavior, and documented fault behaviors.

### 1.2 Reality Boundary & Behavioral Simulator Mandate
> [!IMPORTANT]
> **BEHAVIORAL SIMULATOR DEFINITION**:
> 1. This system is a **behavioral state engine**, NOT an ASIC microcode emulator, firmware decompiler, or generic storage mock.
> 2. No proprietary Hitachi microcode internals are claimed or emulated.
> 3. Every behavioral assertion, state transition, limit, error code, and command output is derived exclusively from the approved documentation set.
> 4. Where official documentation does not define internal behavior, the simulator classifies the item as `DOCUMENTATION_GAP` or `TBD` and maintains strict behavioral isolation.

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                             DOCUMENTATION REALITY BOUNDARY                        │
├──────────────────────────────────────────────────────────────────────────────────┤
│ [SUPPORTED]              - Fully documented behavior verified in manuals        │
│ [CONDITIONAL]            - Documented behavior dependent on options/topology     │
│ [LICENSE_REQUIRED]       - Documented feature gated by specific software license │
│ [FIRMWARE_REQUIRED]      - Feature gated by documented microcode prerequisite    │
│ [CONFIGURATION_REQUIRED] - Requires specific prerequisites (pools, paths, etc.) │
│ [DOCUMENTATION_GAP]      - Missing/unconfirmed; preserved as TBD (never invented)│
│ [NOT_SUPPORTED]          - Explicitly unsupported on VSP 5600 (e.g. Simple REST) │
│ [OUT_OF_SCOPE]           - Physical ASIC timing, raw flash NAND degradation      │
└──────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Core Architectural Principles & System Topology

### 2.1 Single Authoritative State Engine Principle
Management interfaces (Command Control Interface / HORCM CLI and REST API) **MUST NEVER** maintain separate simulation state. Both interfaces function as thin, stateless presentation adapters that translate external protocol requests into canonical operations executed against a single, shared State Engine.

```mermaid
graph TD
    subgraph "External Clients"
        CCI_Client["Host Shell / Scripts (CCI CLI)"]
        REST_Client["REST Client / Storage Navigator / Automation"]
        Admin_Sim["Training / Instructor Harness (/sim/v1)"]
    end

    subgraph "Interface Adapters (Stateless Protocol Mappings)"
        CCI_Adapter["CCI Adapter (HORCM Parser & Output Formatter)"]
        REST_Adapter["REST API Adapter (FastAPI OpenAPI Routing & Job Engine)"]
        Sim_Adapter["Simulation Control Adapter (Clock / Faults / Snapshots)"]
    end

    subgraph "Authoritative Core Engine"
        Lock_Mgr["Centralized Resource Lock Manager"]
        Txn_Engine["17-Stage Transaction Engine & Validator Pipeline"]
        Clock["Deterministic Simulation Clock & Event Scheduler"]
        
        subgraph "Canonical State Engine"
            CSE["Canonical State Tree (In-Memory Modular Store)"]
            Fw_Engine["Capability / License / Firmware Engine"]
            State_Machines["Product-Specific State Machine Dimensions"]
        end
        
        Event_Bus["Canonical Event Bus & SIM / SSB Engine"]
        Audit_Logger["Deterministic Audit Log & Replay Journal"]
    end

    CCI_Client -->|CLI Invocations| CCI_Adapter
    REST_Client -->|HTTP REST Requests| REST_Adapter
    Admin_Sim -->|Simulator Control| Sim_Adapter

    CCI_Adapter -->|Transaction Request| Lock_Mgr
    REST_Adapter -->|Transaction Request| Lock_Mgr
    Sim_Adapter -->|Control Request| Lock_Mgr

    Lock_Mgr --> Txn_Engine
    Txn_Engine --> Fw_Engine
    Txn_Engine --> State_Machines
    Txn_Engine --> CSE
    CSE --> Event_Bus
    CSE --> Audit_Logger
    Clock --> Event_Bus
    Clock --> State_Machines

    CSE -.->|Canonical Read Model| CCI_Adapter
    CSE -.->|Canonical Read Model| REST_Adapter
```

### 2.2 Dual-Interface Invariant & State Convergence
If an administrative action is executed via CCI (e.g., `paircreate`), the exact resulting state must immediately and deterministically be reflected in REST API queries (`GET /v1/objects/storages/{storageDeviceId}/...`), and vice versa.

---

## 3. Canonical State Tree Schema

The simulation state is represented as a single canonical state hierarchy designed to be deterministically serializable for snapshot, restore and replay.

```
SimulatorState
 ├── system: SystemIdentity
 │    ├── model: "VSP 5600" | "VSP 5600H"
 │    ├── serial_number: int
 │    ├── storage_device_id: str (Prefix 900000)
 │    ├── microcode: MicrocodeState (DKCMAIN: TBD, SVP: TBD)
 │    └── licenses: Dict[LicenseId, LicenseRecord]
 ├── hardware: HardwareInventory
 │    ├── controller_chassis: ControllerChassis (R-DKC)
 │    ├── drive_chassis: List[DriveChassis] (DB-xxx)
 │    ├── mp_blades: List[MicroprocessorBlade]
 │    ├── cache_memory: CacheMemoryState (Total, Available, HierarchyMemory)
 │    └── shared_memory: SharedMemoryState (Total, Extension, SnapshotReserve)
 ├── storage: StorageHierarchy
 │    ├── parity_groups: Dict[PGId, ParityGroup]
 │    ├── pools: Dict[PoolId, StoragePool] (DP, Thin Image Pool)
 │    ├── ldevs: Dict[LdevId, LogicalDevice]
 │    └── resource_groups: Dict[ResourceGroupId, ResourceGroup] (VSM virtualization)
 ├── connectivity: ConnectivityState
 │    ├── ports: Dict[PortId, ChannelPort] (FC, iSCSI, NVMe-oF)
 │    ├── host_groups: Dict[HostGroupId, HostGroup]
 │    ├── remote_connections: Dict[RemoteConnectionId, RemoteArrayConnection]
 │    └── remote_path_groups: Dict[PathGroupId, RemotePathGroup]
 ├── replication: ProductReplicationStore
 │    ├── shadowimage: ShadowImageStore (Pairs, MUs 0..2, Cascade L1/L2, DiffTables)
 │    ├── thin_image: ThinImageStore (Snapshots, Clones, SnapshotGroups, CacheDevices)
 │    ├── truecopy: TrueCopyStore (SyncPairs, RemotePaths, FenceLevels)
 │    ├── universal_replicator: UniversalReplicatorStore (AsyncPairs, Journals, JNL-VOLs)
 │    └── gad: GlobalActiveDeviceStore (ActiveActivePairs, Quorums 0..31, IOModes)
 ├── security: SecurityDomain
 │    ├── users: Dict[UserId, UserAccount]
 │    ├── user_groups: Dict[GroupId, UserGroup] (Built-in & Custom Roles)
 │    └── sessions: Dict[SessionToken, AdminSession]
 ├── simulation: SimulationDomain
 │    ├── clock: SimulationClockState
 │    ├── locks: Dict[ResourceId, LockRecord]
 │    ├── jobs: Dict[JobId, AsyncJobRecord]
 │    ├── events: List[CanonicalEvent]
 │    ├── sims: List[ServiceInformationMessage]
 │    ├── faults: Dict[FaultId, ActiveFault]
 │    └── audit_journal: List[JournalEntry]
```

---

## 4. Product-Specific Replication State Dimensions

> [!CAUTION]
> The simulator **DOES NOT** collapse replication state into a universal enum. Every replication product maintains its own multidimensional state tuple according to its primary user guide.

### 4.1 TrueCopy (TC) State Tuple (`MK-98RD9022-08`)
- `pair_status`: `SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS`
- `copy_operation_state`: `Initial_Copy`, `Delta_Resync`, `Idle`, `None`
- `host_access_pvol`: `Read/Write` (always during PAIR/PSUS/PSUE/SSWS)
- `host_access_svol`: `Blocked` (PAIR/COPY), `Read/Write` (PSUS/SSUS), `Read/Write_Takeover` (SSWS)
- `fence_level`: `Never`, `Status`, `Data`
- `failure_state`: `None`, `Path_Failure`, `Update_Copy_Timeout`, `IMPL`
- `copy_pace`: `1..15`

### 4.2 Universal Replicator (UR) State Tuple (`MK-98RD9023-17`)
- `pair_status`: `SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `SSUS`, `PSUE`, `PFUS`, `SSWS`, `HOLD`, `HOLDING`, `HLDE`
- `copy_operation_state`: `Initial_Copy`, `Delta_Resync`, `Journal_Apply`, `Idle`, `None`
- `journal_mirror_state`: `Initial`, `Active`, `Active(Warning)`, `HaltAccept`, `Halting`, `Halt`, `Stopping`, `Stopped`, `Hold`, `Holding`, `Hold(Failure)`
- `journal_pair_state`: `PJNN`, `SJNN`, `PJSN`, `SJSN`, `PJNF`, `SJNF`, `PJSF`, `SJSF`, `PJSE`, `SJSE`, `PJNS`, `SJNS`, `PJES`, `SJES`
- `host_access_pvol`: `Read/Write` (always)
- `host_access_svol`: `Blocked` (PAIR/COPY), `Read/Write` (PSUS/SSUS), `Read/Write_Takeover` (SSWS), `Journal_Wait` (HOLD/HOLDING)
- `split_mode`: `Flush`, `Purge`
- `failure_state`: `None`, `Path_Failure`, `Journal_Overflow`, `Pool_Full`

### 4.3 Global-Active Device (GAD) State Tuple (`MK-98RD9024-19`)
- `pair_status`: `SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS`
- `io_mode`: `Mirror(RL)` `[L/M]`, `Local` `[L/L]`, `Block` `[B/B]` (Separate dimension from `pair_status`)
- `quorum_state`: `Online`, `Blocked`, `Not_Configured`, `Communication_Failure`
- `copy_operation_state`: `Initial_Copy`, `Delta_Resync`, `Idle`, `None`
- `host_access_pvol`: `Read/Write` (Mirror), `Read/Write` (Local), `Blocked` (Block)
- `host_access_svol`: `Read/Write` (Mirror), `Blocked` (Local), `Blocked` (Block)
- `failure_state`: `None`, `Path_Failure`, `Quorum_Failure`, `Split_Brain`

### 4.4 Thin Image (TI / TIA) State Tuple (`MK-98RD9020-16`)
- `pair_status`: `SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUS(SP)`/`PSUP`, `COPY(RS-R)`/`RCPY`, `SMPL(PD)`/`SMPP`, `PSUE`
- `snapshot_clone_state`: `Snapshot_Active`, `Clone_Active`, `None`
- `copy_operation_state`: `Initial_COW`, `Clone_Copy`, `Restore_Copy`, `Idle`, `None`
- `host_access_pvol`: `Read/Write` (always except restore: `Read/Write` with SOM 467 throttle)
- `host_access_svol`: `Blocked` (PAIR/COPY), `Read/Write` (PSUS), `Read-Only` (RCPY)
- `pool_state`: `Normal`, `Warning`, `Depleted`, `Blocked`
- `failure_state`: `None`, `Pool_Depletion`, `Metadata_Exhaustion`, `Cache_Device_Full`

### 4.5 ShadowImage (SI) State Tuple (`MK-98RD9021-16`)
- `pair_status`: `SMPL`, `SMPL(PD)`, `COPY(PD)`/`COPY`, `PAIR`, `COPY(SP)`/`COPY`, `PSUS(SP)`/`PSUS`, `PSUS` [PSUS/SSUS], `COPY(RS)`/`COPY`, `COPY(RS-R)`/`RCPY`, `PSUE`
- `copy_operation_state`: `Initial_Copy`, `Steady_Split_Copy`, `Quick_Split_Snapshot`, `Delta_Resync`, `Quick_Resync`, `Reverse_Copy`, `Quick_Restore`, `Idle`, `None`
- `mu_number`: `0`, `1`, `2` (L1 root); `1`, `2` (L2 node/leaf)
- `cascade_layer`: `L1` (Root), `L2` (Node/Leaf)
- `split_mode`: `Quick`, `Steady`
- `host_access_pvol`: `Read/Write` (always except RCPY: `Read-Only`)
- `host_access_svol`: `Blocked`/`Read-Only` (COPY/PAIR), `Read/Write` (PSUS after split), `Read-Only` (RCPY)
- `failure_state`: `None`, `PSUE_Hardware`, `PSUE_Manual`

---

## 5. 17-Stage Transaction Engine Pipeline

Every administrative mutation must pass sequentially through the 17-stage transaction pipeline. If any stage fails, the transaction is rejected, locks are released, error structures (CCI SSB / REST RFC 7807) are emitted, and the canonical state remains unmodified.

```
 1. authenticate()                 -> Validate caller session token / HORCM credentials
 2. authorize()                    -> Verify RBAC permissions (e.g. Storage Administrator)
 3. validate_syntax()              -> Strict parameter, type, and format validation
 4. resolve_resources()            -> Resolve LDEV IDs, Pool IDs, Port names, VSM mapping
 5. validate_preconditions()       -> Check current volume status, emulation, capacity match
 6. validate_capability()          -> Verify array hardware limits & slot availability
 7. validate_license()             -> Verify required license key active and capacity within range
 8. validate_firmware()            -> Evaluate feature-specific firmware prerequisites
 9. acquire_locks()                -> Centralized deterministic lock acquisition on involved resources
10. build_plan()                   -> Construct atomic mutation delta & transition plan
11. apply_atomically()             -> Mutate canonical state in memory
12. calculate_derived_state()      -> Recompute pool utilization, path status, differential tables
13. generate_events()              -> Produce structured canonical event records
14. generate_sim()                 -> Emit documented SIM codes (e.g. 603000, 620xxx) if triggered
15. write_audit()                  -> Append immutable journal entry with correlation ID
16. release_locks()                -> Release all acquired resource locks
17. format_response()              -> Render documented CLI output or REST 200/202 JSON response
```

---

## 6. Deterministic Simulation Clock & Event Scheduling

### 6.1 No Real-Time Sleep Invariant
> [!IMPORTANT]
> The backend **NEVER** calls `time.sleep()` or relies on wall-clock time for state progression. Replication background copy, split delays, timeout triggers, and journal transfers progress deterministically via a discrete simulation clock.

```python
class SimulationClock:
    def __init__(self, start_timestamp: float = 1700000000.0):
        self._current_time: float = start_timestamp
        self._scheduled_events: List[ScheduledTask] = []
        self._step_counter: int = 0

    @property
    def current_time(self) -> float:
        return self._current_time

    def advance(self, delta_seconds: float) -> List[SimulationEvent]:
        """Advances clock deterministically and executes all events due in interval."""
        target_time = self._current_time + delta_seconds
        executed_events = []
        
        while self._scheduled_events and self._scheduled_events[0].due_time <= target_time:
            task = heapq.heappop(self._scheduled_events)
            self._current_time = task.due_time
            result_events = task.execute()
            executed_events.extend(result_events)
            
        self._current_time = target_time
        return executed_events
```

### 6.2 Deterministic Copy Progression Model
Background copy operations (e.g. ShadowImage initial copy at pace 1..15, GAD initial copy) calculate required simulation delta based on:
$$\text{Duration (seconds)} = \frac{\text{Capacity (MB)}}{\text{Copy Rate (MB/s per pace level)}}$$
When `sim_clock.advance(delta)` is invoked, copy progress percentage is deterministically updated, and state transitions (e.g., `COPY` $\to$ `PAIR`) trigger exactly when progress reaches 100%.

---

## 7. Capability, License & Firmware Prerequisite Engine

### 7.1 Baseline Isolation Principle
- Universal **DKCMAIN** and **SVP** microcode baselines remain **TBD** under [GAP-001](file:///e:/VSP5600/docs/GAPS.md).
- The engine supports a discrete lookup table of **feature-specific prerequisites** backed by exact manual citations.

```python
@dataclass(frozen=True)
class FeatureFirmwarePrerequisite:
    feature_name: str
    product_type: str
    minimum_firmware: str
    condition: str
    source_document: str
    source_page: str

FEATURE_FIRMWARE_REGISTRY = {
    "GAD_REMOTE_CONNECTIVITY": FeatureFirmwarePrerequisite(
        feature_name="GAD Remote Connectivity for VSP 5200/5600",
        product_type="GAD",
        minimum_firmware="90-08-02-00/00",
        condition="Remote array connection between VSP 5600 and remote storage",
        source_document="MK-98RD9024-19",
        source_page="p. 43"
    ),
    "SI_DPVOL_EXPANSION": FeatureFirmwarePrerequisite(
        feature_name="DP-VOL capacity expansion maintaining SI pair status",
        product_type="SI",
        minimum_firmware="90-04-04-00/00",
        condition="VSP 5000 Series DP-VOL expansion",
        source_document="MK-98RD9021-16",
        source_page="p. 89"
    ),
    "REST_DETAILED_API": FeatureFirmwarePrerequisite(
        feature_name="Configuration Manager Detailed REST API",
        product_type="REST",
        minimum_firmware="90-09-32",
        condition="Detailed API support for VSP 5000 series",
        source_document="MK-26VSP1B027-04",
        source_page="p. 2"
    )
}
```

---

## 8. Structured Error Model (Dual SSB & REST Error Architecture)

### 8.1 Dual Error Architecture
When an operation fails, the transaction engine constructs a canonical `SimulatorError` that contains both the documented CCI Sense / SSB codes and the REST HTTP / RFC 7807 error schema.

```python
@dataclass
class SimulatorError(Exception):
    message: str
    error_type: str
    http_status: int
    ssb1: Optional[str] = None
    ssb2: Optional[str] = None
    rest_message_id: Optional[str] = None
    rest_error_code: Optional[str] = None
    source_reference: Optional[str] = None
```

### 8.2 Documented Replication SSB Code Catalog Sample
| Product | SSB1 | SSB2 | Trigger Condition | Source Page |
|---|---|---|---|---|
| SI | `2E31`/`B9A0` | `205B` | Specified MU number is already in use | SI Guide p. 99 |
| SI | `2E31`/`B9A0` | `2326` | P-VOL already has 3 L1 S-VOLs | SI Guide p. 104 |
| SI | `2E31`/`B9A0` | `2398` | Reverse resync rejected: remote pair not PSUS/PSUE | SI Guide p. 108 |
| GAD | `2E31`/`B901` | `FC03` | P-VOL and S-VOL capacity mismatch | GAD Guide p. 585 |
| GAD | `2E31`/`B901` | `FC22` | Quorum disk ID invalid or out of range (0..31) | GAD Guide p. 588 |
| TI | `2E31`/`B901` | `9731` | Restore rejected: shared TC P-VOL not PSUS/PSUE | TI Guide p. 181 |

---

## 9. Centralized Resource Locking & Concurrency Model

All mutating operations acquire hierarchical, deterministic locks on involved resources prior to plan execution to prevent race conditions:

```
Lock Hierarchy (Acquired strictly in order to eliminate deadlocks):
 1. System Configuration Lock (Array-wide lock)
 2. Resource Group / VSM Lock
 3. Storage Pool Lock (DP / TI Pool)
 4. Quorum Disk Lock
 5. Remote Path Group Lock
 6. LDEV Locks (Sorted in ascending LDEV ID order: e.g. LDEV 0x0001 before 0x0002)
 7. Pair / Journal Lock
```

---

## 10. Management Interface Adapter Contracts

### 10.1 CCI Adapter Contract (`HORCM` Protocol Layer)
- **No Fake Prompt Invariant**: CCI runs as a host CLI binary (`paircreate`, `pairsplit`, `raidcom`) interacting via in-band command device (`-d <dev>`) or out-of-band HORCM instance (`-IH<inst>`).
- **Standardized Text Formats**: Produces byte-accurate columnar output for `pairdisplay`, `raidcom get ldev`, `raidcom get snapshot`.

### 10.2 REST API Adapter Contract (Configuration Manager Layer)
- **Base URI Separation**: Real VSP 5000 REST routes use `/v1/objects/storages/{storageDeviceId}/...`.
- **Asynchronous Job Model**: Mutating calls return `HTTP 202 Accepted` with `{"jobId": <id>, "status": "Initializing"}`.
- **Resource Lock Enpoints**: Supports `/v1/objects/storages/{storageDeviceId}/lock` sessions as documented in `MK-26VSP1B027-04` p. 122.

### 10.3 Simulation Control API (`/sim/v1/...`)
Dedicated training and test harness routes completely separated from real VSP APIs:
- `POST /sim/v1/clock/advance`: Deterministically advances simulation clock.
- `POST /sim/v1/snapshots`: Serializes complete canonical state tree to JSON.
- `POST /sim/v1/snapshots/{id}/restore`: Restores canonical state tree.
- `POST /sim/v1/faults/inject`: Injects documented failure (e.g. path failure, quorum blockade).
- `POST /sim/v1/reset`: Resets simulator to default pristine configuration.

---

## 11. Snapshot, Restore & Replay Architecture

```mermaid
sequenceDiagram
    participant Harness as Training / Test Harness
    participant Control as /sim/v1 Simulation Control
    participant Engine as Canonical State Engine
    participant Store as Snapshot Repository

    Harness->>Control: POST /sim/v1/snapshots (name: "before_split")
    Control->>Engine: Freeze & Export Canonical State
    Engine-->>Control: Serialized State Tree (JSON)
    Control->>Store: Save Snapshot "before_split"
    Control-->>Harness: 201 Created (Snapshot ID)

    Note over Harness,Engine: User runs training scenario mutations...

    Harness->>Control: POST /sim/v1/snapshots/{id}/restore
    Control->>Store: Load Snapshot Data
    Control->>Engine: Atomic State Overwrite
    Engine-->>Control: Restore Confirmed
    Control-->>Harness: 200 OK (State Restored to "before_split")
```

---

## 12. Testing Architecture & Verification Strategy

```
Testing Pyramid:
 ├── 1. Unit Tests (Per-component validation, syntax parsers, formula calculations)
 ├── 2. State Transition Matrix Tests (Every documented state transition verified per product)
 ├── 3. Transaction Pipeline Tests (17-stage enforcement, rollback, lock acquisition)
 ├── 4. Dual-Interface Convergence Tests (CCI action -> REST GET; REST action -> CCI pairdisplay)
 ├── 5. SSB/Error Conformance Tests (Invalid operations trigger exact documented SSB codes)
 ├── 6. Deterministic Clock Tests (Time-travel and repeatable scenario execution)
 ├── 7. Snapshot / Restore Tests (State serialization fidelity)
 └── 8. Fault Injection Tests (Path failure, quorum timeout, pool full reactions)
```

---

## 13. First Vertical-Slice Implementation Plan: ShadowImage (SI)

The backend foundation will be proven via a vertical slice implementing ShadowImage local replication:

```
Vertical Slice Scope:
 1. Minimal Storage Infrastructure (LDEVs formatted, capacity check, basic pool).
 2. ShadowImage Data Structures (Pair store, MU 0..2, cascade layer L1).
 3. CCI Pair Commands:
    - paircreate -g <grp> -d <dev> -m <MU#> [-c <pace>] [-split]
    - pairsplit -g <grp> -d <dev> [-m <MU#>]
    - pairresync -g <grp> -d <dev> [-m <MU#>]
    - pairsplit -S -g <grp> -d <dev> [-m <MU#>]
    - pairdisplay -g <grp> -d <dev> -fc
 4. REST Endpoints:
    - POST /v1/objects/storages/{storageDeviceId}/local-copypairs
    - GET /v1/objects/storages/{storageDeviceId}/local-copypairs
    - GET /v1/objects/storages/{storageDeviceId}/local-copypairs/{id}
    - POST /v1/objects/storages/{storageDeviceId}/local-copypairs/{id}/actions/split/invoke
    - POST /v1/objects/storages/{storageDeviceId}/local-copypairs/{id}/actions/resync/invoke
    - DELETE /v1/objects/storages/{storageDeviceId}/local-copypairs/{id}
 5. Deterministic Copy Progression & State Transitions:
    - Initial copy progression: Triggered by explicit paircreate; copy percentage advances deterministically upon clock advance when preconditions are met, completing to PAIR.
    - Split progression: Triggered by explicit pairsplit; transitions to COPY(SP)/PSUS(SP) and reaches PSUS when background split copy completes.
    - Explicit preconditions rule: State transitions occur strictly upon explicit operations and verified preconditions, not automatically solely from clock passage.
 6. Cross-Interface Invariant Test Suite:
    - CCI paircreate -> Verified in REST GET
    - REST split invoke -> Verified in CCI pairdisplay
    - Error handling: SSB error-code assertions where the exact operation-specific mapping has been source-verified; otherwise use the documented structured error contract and mark the mapping as a documentation dependency.
```

---

## 14. Repository Structure & Python Dependencies

```
e:/VSP5600/
 ├── docs/                          <- Project documentation & inventories
 │    ├── architecture/             <- Architecture specifications
 │    └── inventory/                <- CCI & REST inventories
 └── src/vsp5600/                   <- Python package root (Modular Monolith)
       ├── core/                    <- Authoritative State Engine & Clock
       │    ├── state.py            <- Canonical State Tree (Pydantic / dataclasses)
       │    ├── clock.py            <- Deterministic Simulation Clock
       │    ├── locking.py          <- Resource Lock Manager
       │    └── transaction.py      <- 17-Stage Transaction Engine
       ├── domain/                  <- Storage & Replication Domain Models
       │    ├── storage/            <- LDEV, Parity Group, Pool models
       │    ├── replication/        <- Product-specific replication state engines
       │    │    ├── shadowimage.py <- SI state machine & differential tables
       │    │    ├── thin_image.py  <- TI snapshot trees & cache devices
       │    │    ├── truecopy.py    <- TC sync remote state
       │    │    ├── ur.py          <- UR async journals & RIO
       │    │    └── gad.py         <- GAD active-active & quorum
       │    └── security/           <- RBAC & sessions
       ├── capabilities/            <- License & Firmware Prerequisite Engine
       │    ├── licenses.py         <- License registry
       │    └── firmware.py         <- Feature-specific firmware registry
       ├── events/                  <- Canonical Events, SIM & SSB Catalog
       │    ├── sim_catalog.py      <- Documented SIM dictionary
       │    └── ssb_catalog.py      <- SSB1/SSB2 mapping
       ├── adapters/                <- Presentation Layer Protocols
       │    ├── cci/                <- HORCM CLI command parser & output formatter
       │    ├── rest/               <- FastAPI Configuration Manager routes
       │    └── sim_control/        <- /sim/v1 control API
       └── tests/                   <- Comprehensive Test Suites
```

### Dependencies:
- `python >= 3.10`
- `pydantic >= 2.0` (Canonical state validation & immutability schemas)
- `fastapi >= 0.100.0` (REST adapter & OpenAPI schema generation)
- `uvicorn >= 0.22.0` (ASGI server for REST / Sim Control)
- `pytest >= 7.0` (Test execution harness)
- `pytest-asyncio` (Async test support)
