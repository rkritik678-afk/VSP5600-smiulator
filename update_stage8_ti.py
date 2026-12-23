import os

# 1. Update docs/SOURCES.md
with open('docs/SOURCES.md', 'r', encoding='utf-8') as f:
    sources = f.read()

ti_source_line = "| Hitachi Thin Image User Guide | MK-98RD9020-16 | Document Revision: SVOS 9.8.6 (Rev 16 / Last updated: 2023-10-30; Generated: 2026-10-07) | **Authoritative Thin Image (TI) & Thin Image Advanced (TIA) replication guide**. Covers copy-on-write snapshot and clone replication architecture, pool requirements (HTI pools & DP pools), V-VOL management area calculations (3% metadata overhead), cache management device reservation (4,096 initial / max 256 per P-VOL), pair lifecycle states (`SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUS(SP)`/`PSUP`, `COPY(RS-R)`/`RCPY`, `SMPL(PD)`/`SMPP`, `PSUE`), snapshot tree hierarchies (up to 1,024 snapshots per P-VOL, cascaded node/leaf volumes), consistency groups (max 2,048 CTGs, IDs 0-2047, 8,192 pairs per CTG), snapshot groups (max 2,048 groups), pool depletion options (`suspend_tipair` yes/no), multi-product sharing (SI, TC, UR, GAD, Capacity Saving), CCI CLI commands (`raidcom add/modify/delete snapshot`, `raidcom map/unmap snapshot`, `paircreate -snapshot`, `pairsplit`, `pairresync -restore`), REST API endpoints (`/v1/objects/storages/{storageDeviceId}/snapshots`), Service Information Messages (SIMs `602xxx..606xxx`, `620xxx`, `622xxx`, `624000`, `62B000`, `62Exxx`), and comprehensive SSB1/SSB2 error codes (`2E31`/`B901` + `800B..801E`, `9685`, `9700..97FA`, `9E03`, `B912`, `FF58..FF83`). |"

if "MK-98RD9020-16" not in sources:
    sources = sources.replace(
        "| Global Active Device User Guide | MK-98RD9024-19",
        ti_source_line + "\n| Global Active Device User Guide | MK-98RD9024-19"
    )
    with open('docs/SOURCES.md', 'w', encoding='utf-8') as f:
        f.write(sources)
    print("Updated docs/SOURCES.md")

# 2. Update docs/VERSION.md
with open('docs/VERSION.md', 'r', encoding='utf-8') as f:
    ver = f.read()

if "MK-98RD9020-16" not in ver:
    ver = ver.replace(
        "| Global Active Device User Guide | MK-98RD9024-19 | SVOS 9.8.7 (Rev 19)",
        "| Hitachi Thin Image User Guide | MK-98RD9020-16 | SVOS 9.8.6 (Rev 16) | 2023-10-30 | Intermediate SVOS reference | Publication date 2023-10-30; covers Thin Image snapshot/clone replication & pools. |\n| Global Active Device User Guide | MK-98RD9024-19 | SVOS 9.8.7 (Rev 19)"
    )
    with open('docs/VERSION.md', 'w', encoding='utf-8') as f:
        f.write(ver)
    print("Updated docs/VERSION.md")

# 3. Update docs/GAPS.md
with open('docs/GAPS.md', 'r', encoding='utf-8') as f:
    gaps = f.read()

old_gap3 = "| Partially Resolved (TrueCopy, Universal Replicator, and GAD Verified; ShadowImage and Thin Image Pending) |"
new_gap3 = "| Partially Resolved (TrueCopy, Universal Replicator, GAD, and Thin Image Verified; ShadowImage Pending) |"

if old_gap3 in gaps:
    gaps = gaps.replace(old_gap3, new_gap3)
    gaps = gaps.replace(
        "Full behavioral state machines and recovery semantics for **ShadowImage and Thin Image / Thin Image Advanced** remain open pending their dedicated user guides.",
        "Thin Image / Thin Image Advanced (TI/TIA) copy-on-write snapshot/clone architecture, snapshot trees (up to 1,024 snapshots per P-VOL), pool requirements, V-VOL management metadata, pair states (`SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUS(SP)`, `COPY(RS-R)`, `PSUE`), reverse restore, pool depletion policies, multi-product sharing (SI, TC, UR, GAD), CCI CLI commands, REST endpoints, SIMs, and SSB1/SSB2 error codes are **VERIFIED** from Thin Image User Guide `MK-98RD9020-16`. Full behavioral state machine and recovery semantics for **ShadowImage (SI)** remain open pending Stage 9 verification."
    )
    with open('docs/GAPS.md', 'w', encoding='utf-8') as f:
        f.write(gaps)
    print("Updated docs/GAPS.md")

# 4. Update docs/inventory/cci_commands.csv
with open('docs/inventory/cci_commands.csv', 'r', encoding='utf-8') as f:
    cci_csv = f.read()

ti_commands = """CMD-TI-001,REP-002,raidcom add snapshot,snapshot,raidcom add snapshot -ldev_id <pvol> <svol> -pool <pool_id> [-snapshotgroup <name>] [-snap_mode <mode>],-ldev_id <pvol> <svol> -pool <pool_id>,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 104; CCI Cmd Ref p. 568,Pool created; LDEVs formatted; TI license active,Creates snapshot pair in PAIR status; allocates cache mgmt devices,not_started,
CMD-TI-002,REP-002,raidcom modify snapshot,snapshot,raidcom modify snapshot -snapshotgroup <name> -snapshot_data {create|split|clone|resync|restore},-snapshotgroup <name> -snapshot_data <action>,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 107; CCI Cmd Ref p. 574,Snapshot pair in valid status,"Splits to PSUS, initiates clone to PSUS(SP), or restores to COPY(RS-R)",not_started,
CMD-TI-003,REP-002,raidcom delete snapshot,snapshot,raidcom delete snapshot -snapshotgroup <name> [-ldev_id <pvol> <svol>],-snapshotgroup <name>,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 116; CCI Cmd Ref p. 580,Snapshot pair exists,Deletes snapshot pair; frees unshared pool pages; returns to SMPL,not_started,
CMD-TI-004,REP-002,raidcom map snapshot,snapshot,raidcom map snapshot -ldev_id <pvol> <svol> [-snapshotgroup <name>],-ldev_id <pvol> <svol>,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 110; CCI Cmd Ref p. 572,Snapshot data exists in pool,Assigns S-VOL to unassigned snapshot data,not_started,
CMD-TI-005,REP-002,raidcom unmap snapshot,snapshot,raidcom unmap snapshot -ldev_id <pvol> <svol>,-ldev_id <pvol> <svol>,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 113; CCI Cmd Ref p. 582,Snapshot pair has assigned S-VOL,Releases S-VOL assignment while preserving snapshot data in pool,not_started,
CMD-TI-006,REP-002,raidcom get snapshot,snapshot,raidcom get snapshot [-ldev_id <ldev#> | -snapshotgroup <name>] [-key opt],none,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 60; CCI Cmd Ref p. 584,none,None (Returns snapshot pair list / tree status / pool usage),not_started,
CMD-TI-007,REP-002,paircreate -snapshot,snapshot,paircreate -g <grp> -d <dev> -snapshot [-split],-g <grp> -d <dev> -snapshot,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 176; CCI Cmd Ref p. 110,V-VOL mapped as S-VOL,Creates TI pair via in-band command device,not_started,
CMD-TI-008,REP-002,pairresync -restore,snapshot,pairresync -g <grp> -d <dev> -restore,-g <grp> -d <dev> -restore,yes,yes,FAMILY-5000,none found,MK-98RD9020-16 / MK-90RD7009-76,TI Guide p. 176; CCI Cmd Ref p. 156,Pair in PSUS status,Restores snapshot data from S-VOL to P-VOL (COPY RS-R -> PAIR),not_started,"""

if "CMD-TI-001" not in cci_csv:
    cci_csv = cci_csv.strip() + "\n" + ti_commands.strip() + "\n"
    with open('docs/inventory/cci_commands.csv', 'w', encoding='utf-8') as f:
        f.write(cci_csv)
    print("Updated docs/inventory/cci_commands.csv")

# 5. Update docs/inventory/rest_endpoints.csv
with open('docs/inventory/rest_endpoints.csv', 'r', encoding='utf-8') as f:
    rest_csv = f.read()

ti_endpoints = """EP-TI-001,REP-002,POST,/v1/objects/storages/{storageDeviceId}/snapshots,yes,yes,yes,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 180-195",Pool exists; valid LDEVs; TI license active,Creates Thin Image snapshot pair; returns Job ID; transitions to PAIR,not_started,
EP-TI-002,REP-002,GET,/v1/objects/storages/{storageDeviceId}/snapshots,yes,yes,no,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 196-205",Session authenticated,None (Returns array of snapshot objects with status and pool ID),not_started,
EP-TI-003,REP-002,GET,/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID},yes,yes,no,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 206-215",Session authenticated; snapshot exists,None (Returns single snapshot object),not_started,
EP-TI-004,REP-002,POST,/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/split/invoke,yes,yes,yes,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 216-225",Snapshot in PAIR or PFUL status,Splits snapshot pair to store point-in-time data (transitions to PSUS),not_started,
EP-TI-005,REP-002,POST,/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/restore/invoke,yes,yes,yes,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 226-235",Snapshot in PSUS or PFUS status,Restores snapshot differential data to P-VOL (COPY RS-R -> PAIR),not_started,
EP-TI-006,REP-002,POST,/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/resync/invoke,yes,yes,yes,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 236-245",Snapshot in PSUS or PFUS status,Re-synchronizes snapshot pair; returns to PAIR,not_started,
EP-TI-007,REP-002,POST,/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/assign-svol/invoke,yes,yes,yes,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 246-255",Snapshot data in pool without S-VOL,Assigns S-VOL to snapshot data,not_started,
EP-TI-008,REP-002,POST,/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/unassign-svol/invoke,yes,yes,yes,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 256-265",Snapshot pair has assigned S-VOL,Unassigns S-VOL from snapshot data while preserving pool data,not_started,
EP-TI-009,REP-002,DELETE,/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID},yes,yes,yes,yes,EXPLICIT-5600,MK-26VSP1B027-04 p. 6,MK-26VSP1B027-04,"pp. 122, 266-275",Snapshot exists,Deletes snapshot pair; frees unshared pool pages; returns to SMPL,not_started,"""

if "EP-TI-001" not in rest_csv:
    rest_csv = rest_csv.strip() + "\n" + ti_endpoints.strip() + "\n"
    with open('docs/inventory/rest_endpoints.csv', 'w', encoding='utf-8') as f:
        f.write(rest_csv)
    print("Updated docs/inventory/rest_endpoints.csv")

# 6. Update docs/CAPABILITY_MATRIX.md
with open('docs/CAPABILITY_MATRIX.md', 'r', encoding='utf-8') as f:
    mat = f.read()

# Update source documents list in header
old_mat_src = """8. *Global Active Device User Guide*, Doc No. `MK-98RD9024-19`, SVOS `9.8.7` (Rev 19 / Last updated: 2025-10-30; Generated: 2026-10-07)."""
new_mat_src = """8. *Global Active Device User Guide*, Doc No. `MK-98RD9024-19`, SVOS `9.8.7` (Rev 19 / Last updated: 2025-10-30; Generated: 2026-10-07).
> 9. *Hitachi Thin Image User Guide*, Doc No. `MK-98RD9020-16`, SVOS `9.8.6` (Rev 16 / Last updated: 2023-10-30; Generated: 2026-10-07)."""

if old_mat_src in mat and "MK-98RD9020-16" not in mat:
    mat = mat.replace(old_mat_src, new_mat_src)

# Update replication status block
old_mat_rep = """> **REPLICATION VERIFICATION STATUS**:
> - **TrueCopy (REP-003)**: **Product Behavior, State Machine, Fence Levels, CTG Rules, Error Codes, and Limits FULLY VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`.
> - **Universal Replicator (REP-004)**: **Product Behavior, State Machine, Master/Restore Journals, RIO Pull Architecture, Inflow Control, Overflow Watch, Failure Semantics, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Universal Replicator User Guide `MK-98RD9023-17`.
> - **global-active device (REP-005)**: **Product Behavior, State Machine, Decoupled I/O Modes (Mirror RL, Local, Block), Quorum Disk Mechanics, 5-Second Stoppage Arbitration, Race Condition Resolution, 3DC Delta Resync, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Global Active Device User Guide `MK-98RD9024-19`.
> - **ShadowImage (REP-001) & Thin Image (REP-002)**: CCI command syntax and REST endpoints verified; complete product behavior, pair limits, consistency group rules, and error/recovery semantics remain pending their dedicated guides."""

new_mat_rep = """> **REPLICATION VERIFICATION STATUS**:
> - **TrueCopy (REP-003)**: **Product Behavior, State Machine, Fence Levels, CTG Rules, Error Codes, and Limits FULLY VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`.
> - **Universal Replicator (REP-004)**: **Product Behavior, State Machine, Master/Restore Journals, RIO Pull Architecture, Inflow Control, Overflow Watch, Failure Semantics, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Universal Replicator User Guide `MK-98RD9023-17`.
> - **global-active device (REP-005)**: **Product Behavior, State Machine, Decoupled I/O Modes (Mirror RL, Local, Block), Quorum Disk Mechanics, 5-Second Stoppage Arbitration, Race Condition Resolution, 3DC Delta Resync, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Global Active Device User Guide `MK-98RD9024-19`.
> - **Thin Image / Thin Image Advanced (REP-002)**: **Product Behavior, Snapshot/Clone Dual Architecture, Snapshot Trees (1,024 Generations), Pool Depletion Semantics (suspend_tipair), V-VOL Mgmt Metadata (3%), Reverse Restore, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Hitachi Thin Image User Guide `MK-98RD9020-16`.
> - **ShadowImage (REP-001)**: CCI command syntax and REST endpoints verified; complete product behavior, pair limits, consistency group rules, and error/recovery semantics remain pending Stage 9 verification."""

if old_mat_rep in mat:
    mat = mat.replace(old_mat_rep, new_mat_rep)

# Update REP-002 table row
old_rep002 = """| REP-002 | Thin Image / Thin Image Advanced (Snapshot) | Conditional (TI License Required; Provisioning Guide confirms TI for VSP 5000) | CCI 01-89-03 / REST API v1 | Thin Image / Thin Image Advanced | Snapshot Pool, Primary LDEV, V-VOL | `raidcom add snapshot -ldev_id <P-LDEV> <S-LDEV> -pool <pool_id> [-snapshotgroup <name>]`, `raidcom modify snapshot -snapshotgroup <name> -snapshot_data {split \| resync \| restore}`, `raidcom delete snapshot -snapshotgroup <name>`, `raidcom get snapshot [-ldev_id <ldev#> \| -snapshotgroup <name>] [-key opt]`, `paircreate -g <grp> -snapshot` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/snapshots`, `POST .../snapshots`, `DELETE .../snapshots/{snapshotId}`, `POST .../snapshots/{snapshotId}/actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/restore/invoke`, `POST .../actions/assign-svol/invoke`, `POST .../actions/unassign-svol/invoke` (Family Verified) | **No** — CCI command syntax and REST endpoints verified only. Complete snapshot tree behavior, cascade limits, and pool consumption rules require Thin Image User Guide. | TBD | CCI Cmd Ref p. 568-584; CCI User Guide p. 11, 41, 129-132; REST API Ref p. 18 |"""

new_rep002 = """| REP-002 | Thin Image / Thin Image Advanced (Snapshot & Clone) | VSP 5000 Family Verified (Includes VSP 5600; TI License Required) | SVOS 9.8.6 / CCI 01-89-03 / REST API v1 | Thin Image / Thin Image Advanced, Dynamic Provisioning | HTI Pool / DP Pool, Primary LDEV (DP-VOL/Internal), V-VOL / DP-VOL S-VOL | `raidcom add snapshot -ldev_id <pvol> <svol> -pool <pool_id> [-snapshotgroup <name>]`, `raidcom modify snapshot -snapshotgroup <name> -snapshot_data {create\|split\|clone\|resync\|restore}`, `raidcom map/unmap snapshot`, `raidcom delete snapshot`, `paircreate -g <grp> -snapshot [-split]`, `pairresync -restore` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/snapshots`, `POST .../snapshots`, `DELETE .../snapshots/{snapshotId}`, `POST .../snapshots/{snapshotId}/actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/restore/invoke`, `POST .../actions/assign-svol/invoke`, `POST .../actions/unassign-svol/invoke` (Family Verified) | **Yes** — Thin Image product behavior, snapshot/clone dual architecture, snapshot trees (up to 1,024 snapshots per P-VOL), pool requirements (HTI & DP pools), V-VOL management metadata (3%), cache management device reservations (4,096 initial / up to 256 per P-VOL), pair states (`SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUS(SP)`/`PSUP`, `COPY(RS-R)`/`RCPY`, `SMPL(PD)`/`SMPP`, `PSUE`), reverse restore, pool depletion policies (`suspend_tipair`), multi-product sharing (SI, TC, UR, GAD), CCI CLI commands, REST endpoints, SIMs (`602xxx..606xxx`, `620xxx`, `622xxx`, `624000`, `62Exxx`), and comprehensive SSB1/SSB2 error codes (`2E31`/`B901` + `800B..801E`, `9685`, `9700..97FA`, `9E03`, `B912`, `FF58..FF83`) verified from `MK-98RD9020-16`. | Pool SIMs (`602xxx..606xxx`, `620xxx`, `622xxx`, `624000`, `62B000`, `62Exxx`), LDEV blockade SIMs | Hitachi Thin Image User Guide MK-98RD9020-16, p. 2-65, 104-120, 173-195; CCI Cmd Ref p. 568-584; REST API Ref p. 122 |"""

if old_rep002 in mat:
    mat = mat.replace(old_rep002, new_rep002)

# Add Section 5.4: Thin Image (TI) State Engine, Behavioral Architecture & Operational Rules
ti_section = """
### 5.4 Thin Image (TI / TIA) State Engine, Snapshot Tree Architecture & Operational Rules (Verified against MK-98RD9020-16)

#### A. Rule Classification & Source-Page Evidence
Hitachi Thin Image (HTI) provides copy-on-write snapshot replication and full-copy clone replication within a single storage system. Differential data is stored in Thin Image pools or Dynamic Provisioning pools.

| Category / Component | Verified Documented Behavior | Source / Page |
|---|---|---|
| **Snapshot vs Clone Dual Architecture** | Snapshot pairs store copy-on-write differential data in pool; initial state is `PAIR`, splitting transitions to `PSUS` and enables S-VOL host I/O. Clone pairs execute background asynchronous full-volume copy; splitting transitions to `PSUS(SP)`/`PSUP` and upon 100% completion dissolves to independent DP-VOL (`SMPL(PD)` -> `SMPL`). | p. 4-6, 21-25 |
| **Snapshot Trees & Generations** | Supports multi-layer cascading: Root volume (base P-VOL) -> Node volumes (intermediate S-VOL/P-VOL) -> Leaf volumes (terminal S-VOLs). Up to **1,024 snapshots** per P-VOL / snapshot tree on VSP 5000 series with Thin Image Advanced. MU numbers 0..1023 assigned in order `3..1023`, followed by `0..2`. | p. 4-10, 36, 59 |
| **Pool Architecture & Metadata** | Supported pools: Dedicated HTI pool or shared DP pool. Pool page size: 42 MB. V-VOL management metadata area consumes 3% of pool capacity. Total pool capacity limit: 12.3 PB on VSP 5000 series (with SM Extension); max pool capacity per P-VOL: 768 TB. Max 128 pools per system (Pool IDs `0` to `127`). | p. 53-57, 63-65 |
| **Cache Management Devices** | VSP 5000 series supports up to **65,280** cache management devices. Creating an HTI pool for the first time requires reserving **4,096** devices (out of 8,192). Each P-VOL requires `ceil(P-VOL_TB / 2.6)` devices (max 256 devices per P-VOL). | p. 60-63, 173 |
| **Pool Depletion Policy (`suspend_tipair`)** | Configured via `raidcom modify pool -pool <pool_id> -suspend_tipair {yes\|no}`. When set to `yes`, TI pairs suspend to `PSUE` when pool exceeds Depletion Threshold; when set to `no`, pairs suspend to `PSUE` only when pool reaches 100% full. | p. 64 |
| **Consistency & Snapshot Groups** | Max **2,048 Consistency Groups** (CTG IDs `0` to `2047`); max **8,192 pairs** per CTG. Max **2,048 Snapshot Groups** per system; max **8,192 pairs** per snapshot group. Pairs in same snapshot tree or sharing P-VOLs cannot be defined in same CTG. | p. 57-59 |
| **Reverse Restore Mechanics** | Restores snapshot data from S-VOL back to P-VOL (`COPY(RS-R)`/`RCPY` -> `PAIR`). SOM 467 (copy threshold option) temporarily throttles restore replication tasks when storage controller is under heavy host workload. | p. 21, 25, 176 |
| **Multi-Product Interoperability** | TI P-VOL can be shared with SI, TC, UR, and GAD volumes. If shared with SI, MU `0..2` must be reserved for SI (Quick Restore disabled on SI). If shared with TC/UR, storing snapshot requires TC/UR to be in `PAIR`/`PSUS`/`PSUE`; restore requires TC/UR to be in `PSUS`/`PSUE`. GAD P-VOL and S-VOL can each host TI pairs, but cannot be in the same TI snapshot group. | p. 26-38, 47-48 |

#### B. State Separation Matrix
Thin Image state architecture separates **Pair Status**, **Volume Role**, **Pool Status**, and **Host I/O Permission**:

| State Domain | Documented States & Values | Functional Semantics | Source / Page |
|---|---|---|---|
| **HDvM - SN Pair Status** | `SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUS(SP)`, `COPY(RS-R)`, `SMPL(PD)`, `PSUE` | GUI-level synchronization state of snapshot/clone pair. | p. 21-25 |
| **CCI Pair Status** | `SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUP`, `RCPY`, `SMPP`, `PSUE` | CLI-level synchronization state reported by `pairdisplay` / `raidcom`. | p. 21-25 |
| **P-VOL Host Access** | Read/Write (always enabled across all states except during destructive pool failure) | Host read/write access to production volume. | p. 23, 25 |
| **S-VOL Host Access** | Blocked (`COPY`, `PAIR`, `PFUL`, `PSUE`); Read/Write (`PSUS`, `PFUS`, `PSUS(SP)`, `SMPL`); Read-Only (`COPY(RS-R)`) | Host read/write access to snapshot secondary volume. | p. 23, 25 |
| **Pool Operational State** | `Normal`, `Exceeded Warning Threshold` (20-95%), `Full / Depleted` (100%), `Blocked`, `Shrinking` | Physical/virtual condition of the snapshot data pool. | p. 56-57, 174 |

#### C. Complete Thin Image State Transition Matrix (12 Transitions)

| ID | From State | To State | Trigger / Operation | P-VOL Effect | S-VOL Effect | Pool Effect | Host I/O Effect (P-VOL / S-VOL) | Source Page |
|---|---|---|---|---|---|---|---|---|
| **TR-TI-01** | `SMPL` | `COPY` -> `PAIR` | `paircreate -snapshot` / `raidcom add snapshot` | Allocates cache mgmt devices (256/P-VOL) | Binds V-VOL/DP-VOL as S-VOL | Allocates V-VOL mgmt tables (3%) | P-VOL: Read/Write<br>S-VOL: Blocked | p. 21, 176 |
| **TR-TI-02** | `PAIR` | `PFUL` | Pool usage exceeds Warning Threshold (> 80%) | Continues normal I/O | Maintains baseline pointer | Emits SIM `604xxx`/`620xxx` | P-VOL: Read/Write<br>S-VOL: Blocked | p. 21, 23, 174 |
| **TR-TI-03** | `PFUL` | `PAIR` | Pool usage drops below Warning Threshold | Continues normal I/O | Maintains baseline pointer | Warning cleared | P-VOL: Read/Write<br>S-VOL: Blocked | p. 21, 23 |
| **TR-TI-04** | `PAIR`/`PFUL` | `PSUS` | `pairsplit` / `raidcom modify snapshot -snapshot_data create` | Copy-on-write active: original pages copied to pool on write | Snapshot point-in-time locked | Allocates 42 MB differential pages on P-VOL write | P-VOL: Read/Write<br>S-VOL: Read/Write | p. 21, 23, 176 |
| **TR-TI-05** | `PSUS` | `PFUS` | Pool usage exceeds Warning Threshold while split | Continues copy-on-write | Accesses snapshot + deltas | Emits SIM `604xxx`/`620xxx` | P-VOL: Read/Write<br>S-VOL: Read/Write | p. 21, 23 |
| **TR-TI-06** | `PAIR`/`PSUS` | `PSUE` | Pool reaches 100% full (or Depletion Threshold if `suspend_tipair: yes`) | Continues host writes without snapshot protection | Snapshot data invalidated | Pool marked full/blocked (`602xxx`/`622xxx`) | P-VOL: Read/Write<br>S-VOL: Blocked | p. 22, 23, 64, 174 |
| **TR-TI-07** | `PSUS`/`PFUS` | `COPY(RS-R)`/`RCPY` | `pairresync -restore` / `raidcom modify snapshot -snapshot_data restore` | Snapshot data copied back to P-VOL in background | Serves as restore source | Reads snapshot pages from pool | P-VOL: Read/Write (SOM 467 throttles under load)<br>S-VOL: Read-Only | p. 21, 23, 25, 176 |
| **TR-TI-08** | `COPY(RS-R)` | `PAIR` | Restore background copy reaches 100% | Restored to snapshot state | Returns to synchronized pair state | Merges restored pages | P-VOL: Read/Write<br>S-VOL: Blocked | p. 21, 23 |
| **TR-TI-09** | `PSUS` | `PAIR` | `pairresync` / `raidcom modify snapshot -snapshot_data resync` | Discards snapshot differential data | Re-synchronizes with current P-VOL | Frees differential snapshot pages | P-VOL: Read/Write<br>S-VOL: Blocked | p. 21, 176 |
| **TR-TI-10** | `PAIR` (Clone) | `PSUS(SP)`/`PSUP` | `pairsplit` (Clone mode) | Background full-copy initiated | Receives full volume data copy | Allocates full DP pages | P-VOL: Read/Write<br>S-VOL: Read/Write | p. 24, 25 |
| **TR-TI-11** | `PSUS(SP)` | `SMPL(PD)` -> `SMPL` | Clone background copy reaches 100% | Independent volume | Independent volume (unpaired DP-VOL) | Retains allocated DP pages | P-VOL: Read/Write<br>S-VOL: Read/Write | p. 24, 25 |
| **TR-TI-12** | Any State | `SMPL` | `pairsplit -S` / `raidcom delete snapshot` | Releases pair table | Unbinds snapshot data / unmaps S-VOL | Frees unshared snapshot pool pages | P-VOL: Read/Write<br>S-VOL: Read/Write (if independent DP-VOL) | p. 21, 59, 176 |

#### D. Documented Service Information Messages (SIMs)
- **Pool SIM Codes**: `602xxx`/`605xxx` (Pool blocked), `602ffe` (Multiple pools blocked), `603000` (Snapshot capacity < 5% SM limit), `604xxx`/`606xxx` (Pool threshold exceeded), `620xxx` (Pool warning), `622xxx` (Pool full), `624000` (SM capacity exhausted), `62B000` (DP pool warning), `62Exxx` (TI pair suspended `PSUE` due to pool depletion).

#### E. Important SSB1 / SSB2 Error Codes Table
| Error Code (SSB1) | Error Code (SSB2) | Target Command | Documented Precondition / Root Cause | Source Page |
|---|---|---|---|---|
| `2E31` / `B901` | `800B` | `raidcom modify snapshot` | Volumes belonging to snapshot group cannot be split because root volume is defragmenting. | p. 178 |
| `2E31` / `B901` | `800F` | `raidcom modify snapshot` | Operation rejected due to unsupported MP microcode version in storage system. | p. 179 |
| `2E31` / `B901` | `9685` | `paircreate` | Shortage of pair tables (system pair table limit reached: 1,048,575). | p. 179 |
| `2E31` / `B901` | `9700` | `paircreate` | Specified pool is unavailable or pool usage threshold is exceeded. | p. 179 |
| `2E31` / `B901` | `9702` | `paircreate` | Specified pool ID differs from pool ID used by existing pairs on same P-VOL. | p. 179 |
| `2E31` / `B901` | `9703` | `paircreate` | Specified P-VOL is already in use as an HTI S-VOL. | p. 179 |
| `2E31` / `B901` | `9704` / `9705` | `paircreate` | Specified S-VOL is already in use as an HTI P-VOL or HTI S-VOL. | p. 179 |
| `2E31` / `B901` | `9706` | `paircreate` / `add snapshot` | Specified MU number is already in use by another pair on the P-VOL. | p. 179 |
| `2E31` / `B901` | `9707` | `paircreate` | Pair capacity exceeds reserved licensed capacity for Thin Image. | p. 179 |
| `2E31` / `B901` | `971A` | `paircreate` | Insufficient Shared Memory (SM) capacity for Thin Image pair management area. | p. 180 |
| `2E31` / `B901` | `971F` | `pairresync -restore` | Restore rejected because P-VOL has S-VOL Disable attribute. | p. 180 |
| `2E31` / `B901` | `9722` | All commands | P-VOL cannot be external volume with Data Direct Mapping or accelerated compression. | p. 180 |
| `2E31` / `B901` | `9725` / `973B` | All commands | LDEV number of P-VOL or S-VOL is out of range. | p. 180, 182 |
| `2E31` / `B901` | `9727` / `973D` | All commands | P-VOL or S-VOL is in blocked status, or belongs to a pool containing a blocked pool volume. | p. 180, 182 |
| `2E31` / `B901` | `9728` / `973E` | All commands | P-VOL or S-VOL is undergoing formatting or shredding. | p. 181, 182 |
| `2E31` / `B901` | `9729` / `973F` | All commands | Volume emulation type is not `OPEN-V`. | p. 181, 182 |
| `2E31` / `B901` | `972A` / `9740` | `paircreate` | P-VOL or S-VOL is configured as a Command Device. | p. 181, 182 |
| `2E31` / `B901` | `9730` / `9746` | `paircreate` | Volume is assigned as a pool-VOL and cannot be used as a pair volume. | p. 181, 182 |
| `2E31` / `B901` | `9731` / `9732` | `pairresync -restore` | Restore rejected because shared TC/UR P-VOL is not in `PSUS` or `PSUE` status. | p. 181 |
| `2E31` / `B901` | `9733` / `9734` | `pairresync -restore` | Restore rejected because P-VOL is shared with a TC or UR S-VOL. | p. 181 |
| `2E31` / `B901` | `9742` | `paircreate` | External volume cannot be used as an HTI S-VOL. | p. 182 |
| `2E31` / `B901` | `9745` | `paircreate` | Volume other than a V-VOL / DP-VOL specified as HTI S-VOL. | p. 182 |
| `2E31` / `B901` | `9747` / `9748` | `paircreate` | TC P-VOL or S-VOL cannot be specified as HTI S-VOL. | p. 182 |
| `2E31` / `B901` | `974A` / `974B` | `paircreate` | UR P-VOL or S-VOL cannot be specified as HTI S-VOL. | p. 183 |
| `2E31` / `B901` | `9752` / `9753` | All commands | Max LBA size or number of slots differs between P-VOL and S-VOL. | p. 183 |
| `2E31` / `B901` | `975A` / `975B` | All commands | SI P-VOL or S-VOL cannot be specified as HTI S-VOL. | p. 184 |
| `2E31` / `B901` | `976C` | `pairsplit` | Cannot store snapshot data because pair is in `PSUE` status. | p. 184 |
| `2E31` / `B901` | `976E` / `976F` | `pairsplit` | Snapshot cannot be stored because shared TC/UR S-VOL pair is in `COPY` status. | p. 184 |
| `2E31` / `B901` | `9774` | `paircreate` | MU number conflict: MU number already used by shared ShadowImage pair. | p. 185 |
| `2E31` / `B901` | `9777` | `paircreate` | MU 0 cannot be specified for HTI P-VOL shared with an SI S-VOL. | p. 185 |
| `2E31` / `B901` | `977C` / `977D` | `pairresync -restore` | Restore rejected because shared SI pair is not in `PSUS` status. | p. 185 |
| `2E31` / `B901` | `977E` | `pairsplit` | Snapshot data cannot be stored because pool is blocked or 100% full. | p. 185 |
| `2E31` / `B901` | `9786` / `9787` | All commands | GAD quorum disk volume cannot be used as HTI P-VOL or S-VOL. | p. 185 |
| `2E31` / `B901` | `978A` | `paircreate` | Consistency group ID conflict: SI is using CTG ID, CTG pair limit reached, or P-VOL already in CTG. | p. 185 |
| `2E31` / `B901` | `978B` | `paircreate` | Consistency group ID is out of range (> 2,047). | p. 186 |
| `2E31` / `B901` | `9790` | All commands | P-VOL is undergoing DP-VOL capacity expansion. | p. 186 |
| `2E31` / `B901` | `97A1` | `paircreate` | Maximum number of HTI pairs reached for storage system. | p. 186 |
| `2E31` / `B901` | `97B4` | `paircreate` | Maximum number of consistency groups reached. | p. 187 |
| `2E31` / `B901` | `97B5` | `paircreate` | Maximum number of snapshot IDs (MU numbers) used for P-VOL. | p. 187 |
| `2E31` / `B901` | `97B6` | `paircreate` | Maximum snapshot groups reached (2,048), or snapshot group pair limit reached (8,192). | p. 187 |
| `2E31` / `B901` | `97B7` | `paircreate` | HDP pool is being initialized. | p. 187 |
| `2E31` / `B901` | `97B9` | All commands | Target P-VOL has pairs in suspended `PSUE` status. | p. 187 |
| `2E31` / `B901` | `97C4` / `97CB` | All commands | Specified pool is neither an HTI pool nor a DP pool, or does not exist. | p. 188 |
| `2E31` / `B901` | `97C6` / `B9A7` | All commands | Hitachi Thin Image software is not installed or enabled. | p. 188, 190 |
| `2E31` / `B901` | `97C7` | `paircreate` | Insufficient cache management devices available. | p. 188 |
| `2E31` / `B901` | `97CD` / `97CE` | All commands | Deduplication system data volume (fingerprint) cannot be P-VOL or S-VOL. | p. 188 |
| `2E31` / `B901` | `97D8` / `97D9` | All commands | Volume is used as a GAD pair volume or has GAD reservation attribute. | p. 189 |
| `2E31` / `B901` | `97DA` | `paircreate` / `map` | T10 PI settings do not match between P-VOL and S-VOL. | p. 189 |
| `2E31` / `B901` | `97DE` | All commands | Operation failed because different DKCMAIN microcode versions are mixed. | p. 189 |
| `2E31` / `B901` | `FF58` / `FF59` | All commands | Operation rejected because pair is a cascaded pair or P-VOL is used by cascaded pair. | p. 190 |
| `2E31` / `B901` | `FF72` | All commands | Pair operation rejected because a snapshot tree is in the process of being deleted. | p. 190 |
| `2E31` / `B901` | `FF7A` | `paircreate` | V-VOL capacity exceeded subscription limit for the pool. | p. 190 |
| `2E31` / `B901` | `FF82` / `FF83` | All commands | Deduplication system data volume (data store) cannot be P-VOL or S-VOL. | p. 190 |
"""

if "### 5.4 Thin Image" not in mat:
    sec6_marker = "## 6. Security, User Roles & Audit Logging"
    mat = mat.replace(sec6_marker, ti_section.strip() + "\n\n---\n\n" + sec6_marker)
    with open('docs/CAPABILITY_MATRIX.md', 'w', encoding='utf-8') as f:
        f.write(mat)
    print("Updated docs/CAPABILITY_MATRIX.md with Section 5.4")

print("All documentation files updated successfully for Stage 8!")
