# Phase 5 Replication Engine Architecture

**Target Platform**: Hitachi Virtual Storage Platform 5600 / VSP 5600H (VSP 5000 Series)  
**Layer**: Replication Engine Subsystem (ShadowImage, Thin Image, TrueCopy, Universal Replicator, Global-Active Device)  
**Architecture**: Authoritative Behavioral Simulation Backend  

---

## 1. Architectural Overview

Phase 5 implements the authoritative **Replication Engine** on top of the Canonical State Engine (Phase 2), Core Storage & Hardware Engine (Phase 3), and Connectivity & Host Engine (Phase 4).

The Replication Engine unifies five primary Hitachi replication technologies into a single canonical state store (`ProductReplicationStore`):

1. **ShadowImage (SI)**: In-system full-copy local volume replication with multi-tier cascading (L1/L2), consistency groups (CTG 0..127), MU numbers (0..2), steady/quick splits, reverse restore, and differential table allocation.
2. **Thin Image / Thin Image Advanced (TI/TIA)**: In-system point-in-time snapshot and clone engine utilizing V-VOLs and storage pool capacity with copy-on-write differential tracking and up to 1,024 snapshots per P-VOL.
3. **TrueCopy (TC)**: Synchronous remote replication across Fibre Channel / iSCSI remote paths with strict fence level enforcement (`Never`, `Status`, `Data`), CTG support (0..255), and path failure state propagation.
4. **Universal Replicator (UR)**: Asynchronous remote replication utilizing master/restore journals (JIDs 0..255), DP-VOL journal volumes, RIO pull data transfer, Inflow Control (80% throttling), and Data Overflow Watch (0..600s).
5. **Global-Active Device (GAD)**: Synchronous active-active clustering engine with cross-system VSM virtualization, Quorum Disk arbitration (IDs 0..31), decoupled I/O modes (`Mirror (RL)` [L/M], `Local` [L/L], `Block` [B/B]), and ALUA path integration.

```
                         ┌──────────────────────────────────────────┐
                         │       CanonicalStateTree (state.py)      │
                         └────────────────────┬─────────────────────┘
                                              │
                      ┌───────────────────────┴────────────────────────┐
                      ▼                                                ▼
        ┌───────────────────────────┐                    ┌───────────────────────────┐
        │      StorageHierarchy     │                    │  ProductReplicationStore  │
        │  (LDEVs, Pools, Parity)   │                    │ (SI, TI, TC, UR, GAD, CG) │
        └─────────────┬─────────────┘                    └─────────────┬─────────────┘
                      │                                                │
                      │         ┌────────────────────────────┐         │
                      └────────►│ Transaction Engine (17 st) │◄────────┘
                                │  - Granular Lock Hierarchy │
                                │  - Precondition Guards     │
                                │  - Reversible Mutations    │
                                │  - Audit & SIM Events      │
                                └─────────────┬──────────────┘
                                              │
                         ┌────────────────────┴─────────────────────┐
                         ▼                                          ▼
            ┌──────────────────────────┐               ┌──────────────────────────┐
            │   HostVisibilityEngine   │               │   Presentation Adapters  │
            │  (Host Access State,     │               │   (CCI HORCM / REST API) │
            │   Read/Write Filtering)  │               └──────────────────────────┘
            └──────────────────────────┘
```

---

## 2. Component Structure & Product Specifications

### 2.1 Unified Replication Store (`ProductReplicationStore`)
Located in `src/vsp5600/core/state.py`, this store holds the authoritative state for all replication pairs and infrastructure:
- `shadowimage_pairs`: `Dict[str, ShadowImagePair]` (Key: `{pvol_ldev_id}:{mu_number}`)
- `thinimage_pairs`: `Dict[str, ThinImagePair]` (Key: `{pvol_ldev_id}:{snapshot_id}`)
- `truecopy_pairs`: `Dict[str, TrueCopyPair]` (Key: `{local_ldev_id}:{remote_serial}:{remote_ldev_id}`)
- `ur_journals`: `Dict[int, UrJournal]` (Key: `journal_id` 0..255)
- `ur_pairs`: `Dict[str, UniversalReplicatorPair]` (Key: `{local_ldev_id}:{journal_id}:{remote_ldev_id}`)
- `gad_quorums`: `Dict[int, QuorumDisk]` (Key: `quorum_id` 0..31)
- `gad_pairs`: `Dict[str, GadPair]` (Key: `{pvol_ldev_id}:{remote_serial}:{svol_ldev_id}`)
- `remote_systems`: `Dict[int, RemoteSystem]` (Key: `serial_number`)
- `consistency_groups`: `Dict[str, ConsistencyGroup]` (Key: `{type}:{ctg_id}`)

---

### 2.2 ShadowImage (SI) Engine
- **Source Module**: `src/vsp5600/domain/replication/shadowimage.py`
- **Pair Lifecycle States**: `SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `COPY(SP)`, `COPY(RS)`
- **Multi-Tier Cascading**:
  - **L1 Layer**: P-VOL $\to$ S-VOL with MU numbers 0..2 (up to 3 secondary volumes per primary).
  - **L2 Layer**: L1 S-VOL acts as node P-VOL $\to$ L2 S-VOL with MU numbers 1..2 (up to 2 secondaries per L1 target). Total max 9 targets in cascade topology.
- **Split Modes**:
  - **Steady Split**: Background sync completion prior to transition to `PSUS`.
  - **Quick Split**: Immediate transition to `PSUS(SP)` allowing S-VOL host read/write access while background copy completes asynchronously.
- **Differential Table Math**:
  - Slot Size = 256 KB.
  - Slots per Differential Table = 20,448 (representing ~5 GB per diff table).
  - Formula: $\text{Differential Tables} = \lceil \frac{\text{LDEV Size in Slots}}{20448} \rceil$.
  - Pair Tables: Up to 36 differential tables managed per pair table.

---

### 2.3 Thin Image (TI) Engine
- **Source Package**: `src/vsp5600/domain/replication/thinimage/`
- **Pair Types**: `SNAPSHOT` (Point-in-Time CoW copy) and `CLONE` (Background full-copy snapshot).
- **Snapshot Capacity**: Up to 1,024 snapshots per P-VOL indexed by `snapshot_id` (0..1023).
- **Pool Management**: Snapshot differential delta blocks allocated dynamically from designated Thin Image DP/Snapshot Pools.
- **Pair Lifecycle States**: `SMPL`, `COPY`, `PAIR`, `PFUL` (Pool Full warning), `PSUS` (Split/Consistent), `PSUE` (Error/Depleted), `COPY(RS-R)` (Reverse restore).

---

### 2.4 TrueCopy (TC) Engine
- **Source Package**: `src/vsp5600/domain/replication/truecopy/`
- **Replication Mode**: Synchronous remote replication with zero RPO.
- **Fence Levels**:
  - `Data`: Primary volume blocks host write I/O if remote copy fails or remote path goes down (prevents split-brain data divergence).
  - `Status`: Primary volume rejects host write I/O if pair state cannot be confirmed.
  - `Never`: Primary volume allows host write I/O to continue, transitioning pair to `PSUS`/`PSUE` upon remote communication failure.
- **Path Failure Propagation**: Monitored through `RemotePathGroup` and `RemotePath` status. When all remote paths fail, pairs transition deterministically according to fence policy.

---

### 2.5 Universal Replicator (UR) Engine
- **Source Package**: `src/vsp5600/domain/replication/universal_replicator/`
- **Replication Mode**: Asynchronous remote replication utilizing journal volume staging and RIO pull transport.
- **Journal Architecture**:
  - Master Journal (MCU) & Restore Journal (RCU) across IDs `0..255`.
  - Staging via Journal Volumes (DP-VOLs, minimum 10 GB each).
- **Flow Control & Congestion Management**:
  - **Inflow Control**: Triggered when journal capacity reaches 80% utilization, throttling primary host write throughput.
  - **Data Overflow Watch**: Configurable timer (0..600s). If journal utilization remains 100% for the watch duration, pairs transition to `PSUS(PFUS)` / `PSUE`.

---

### 2.6 Global-Active Device (GAD) Engine
- **Source Package**: `src/vsp5600/domain/replication/gad/`
- **Clustering Mode**: Synchronous Active-Active dual-controller cross-site storage virtualization.
- **Quorum Arbitration**:
  - External Quorum Disks (`0..31`) located on external storage or iSCSI witness.
  - Heartbeat status: `NORMAL`, `SUSPENDED`, `FAILED`.
  - In the event of inter-switch link (ISL) failure, primary and secondary systems race to claim Quorum disk lock; winner continues I/O in `Local (L/L)` mode, loser suspends and blocks I/O (`Block (B/B)`).
- **Decoupled I/O Modes**:
  - `Mirror (RL)`: Synchronized active-active operation with bidirectional remote mirroring.
  - `Local (L/L)`: Standalone active operation (remote partner down or suspended).
  - `Block (B/B)`: Host I/O blocked to prevent data inconsistency.

---

## 3. Cross-Replication Interoperability & Invariant Rules

The Replication Engine enforces strict cross-product rules validated by `domain/replication/common/validation.py`:

1. **Volume Role Isolation**:
   - Command Devices cannot participate in replication pairs (`PreconditionError`).
   - Pool Volumes (`is_pool_vol=True`) cannot be used as P-VOL or S-VOL (`PreconditionError`).
2. **Capacity Matching**:
   - P-VOL and S-VOL must have identical capacity and block geometry (byte-for-byte match).
3. **Multi-Product Sharing (GAD + SI / GAD + UR)**:
   - GAD primary or secondary volume may serve as P-VOL for local ShadowImage or Thin Image snapshot.
   - GAD pairs can combine with Universal Replicator to form 3DC Delta Resync configurations.
4. **Consistency Group Namespaces**:
   - ShadowImage CTG IDs: `0..127` (Max 128 CTGs, 8,192 pairs per CTG).
   - TrueCopy / UR CTG IDs: `0..255`.
   - GAD CTG IDs: `0..1023`.
5. **Host I/O Visibility Gate**:
   - Integrated into `HostVisibilityEngine` in `domain/replication/integration/host_visibility.py`.
   - Host write and read access are gated based on replication pair status:
     - SI S-VOL in `COPY`/`PAIR` state: `Blocked`.
     - SI S-VOL in `PSUS` state: `Read_Write`.
     - GAD volume in `Block (B/B)` mode: `Blocked`.
     - GAD volume in `Mirror` or `Local` mode: `Read_Write`.

---

## 4. Concurrency, Locking, and Transaction Integration

Replication operations execute within the authoritative 17-stage Transaction Engine with deadlock-free hierarchical resource locking:

$$\text{REMOTE\_SYSTEM (4A)} \to \text{QUORUM (4B)} \to \text{JOURNAL (4C)} \to \text{CONSISTENCY\_GROUP (4D)} \to \text{LDEV (6)} \to \text{PAIR (7)}$$

- **Locking Hierarchy**:
  - `QUORUM`: Locks quorum arbitration resource during race resolution.
  - `JOURNAL`: Locks UR Master/Restore journal during volume addition/deletion or flow-control evaluation.
  - `CONSISTENCY_GROUP`: Locks entire CTG during atomic group split (`pairsplit -g`) or group resync.
  - `PAIR`: Locks specific replication pair record during creation, status transition, split, resync, or deletion.
- **Rollback Safety**: Any validation failure (e.g. non-existent LDEV, capacity mismatch, duplicate MU) rolls back all clones and leaves `CanonicalStateTree` unchanged.
- **Deterministic Replay & Snapshot/Restore**:
  - Complete replication topologies serialize to standard JSON and restore with 100% bit-for-bit equality.
  - Independent replay of replication event streams yields identical pair tables, sync percentages, and operational states.
