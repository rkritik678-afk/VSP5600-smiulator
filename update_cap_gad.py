# Script to update CAPABILITY_MATRIX.md with GAD Section 5.3 and updated header/table entries
with open('docs/CAPABILITY_MATRIX.md', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update source documents header
old_src = """8. *Virtual Storage Platform Family CCI Command Reference*, Doc No. `MK-90RD7009-76`, CCI `01-89-03` (Last updated: 2026-09-02).  
> 5. *Virtual Storage Platform Block Storage REST API Reference*, Doc No. `MK-26VSP1B027-04`, Document Version `A3-05-4x, A0-05-4x` (Rev 04 / Last updated: 2026-09-29).
> 6. *Hitachi TrueCopy® User Guide*, Doc No. `MK-98RD9022-08`, SVOS `9.6.0` (Rev 08 / Last updated: 2023-10-30).
> 7. *Universal Replicator User Guide*, Doc No. `MK-98RD9023-17`, SVOS `9.8.6` (Rev 17 / Publication date: 2023-10-30; Generated: 2026-10-07)."""

new_src = """8. *Virtual Storage Platform Family CCI Command Reference*, Doc No. `MK-90RD7009-76`, CCI `01-89-03` (Last updated: 2026-09-02).  
> 5. *Virtual Storage Platform Block Storage REST API Reference*, Doc No. `MK-26VSP1B027-04`, Document Version `A3-05-4x, A0-05-4x` (Rev 04 / Last updated: 2026-09-29).
> 6. *Hitachi TrueCopy® User Guide*, Doc No. `MK-98RD9022-08`, SVOS `9.6.0` (Rev 08 / Last updated: 2023-10-30).
> 7. *Universal Replicator User Guide*, Doc No. `MK-98RD9023-17`, SVOS `9.8.6` (Rev 17 / Publication date: 2023-10-30; Generated: 2026-10-07).
> 8. *Global Active Device User Guide*, Doc No. `MK-98RD9024-19`, SVOS `9.8.7` (Rev 19 / Last updated: 2025-10-30; Generated: 2026-10-07)."""

if old_src in content:
    content = content.replace(old_src, new_src)
    print("Updated source documents in header")

# 2. Update Replication status block
old_rep_status = """> **REPLICATION VERIFICATION STATUS**:
> - **TrueCopy (REP-003)**: **Product Behavior, State Machine, Fence Levels, CTG Rules, Error Codes, and Limits FULLY VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`.
> - **Universal Replicator (REP-004)**: **Product Behavior, State Machine, Master/Restore Journals, RIO Pull Architecture, Inflow Control, Overflow Watch, Failure Semantics, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Universal Replicator User Guide `MK-98RD9023-17`.
> - **ShadowImage (REP-001), Thin Image (REP-002), global-active device (REP-005)**: CCI command syntax and REST endpoints verified; complete product behavior, pair limits, consistency group rules, and error/recovery semantics remain pending their dedicated guides."""

new_rep_status = """> **REPLICATION VERIFICATION STATUS**:
> - **TrueCopy (REP-003)**: **Product Behavior, State Machine, Fence Levels, CTG Rules, Error Codes, and Limits FULLY VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`.
> - **Universal Replicator (REP-004)**: **Product Behavior, State Machine, Master/Restore Journals, RIO Pull Architecture, Inflow Control, Overflow Watch, Failure Semantics, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Universal Replicator User Guide `MK-98RD9023-17`.
> - **global-active device (REP-005)**: **Product Behavior, State Machine, Decoupled I/O Modes (Mirror RL, Local, Block), Quorum Disk Mechanics, 5-Second Stoppage Arbitration, Race Condition Resolution, 3DC Delta Resync, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Global Active Device User Guide `MK-98RD9024-19`.
> - **ShadowImage (REP-001) & Thin Image (REP-002)**: CCI command syntax and REST endpoints verified; complete product behavior, pair limits, consistency group rules, and error/recovery semantics remain pending their dedicated guides."""

if old_rep_status in content:
    content = content.replace(old_rep_status, new_rep_status)
    print("Updated replication status block")

# 3. Update REP-005 table row
old_rep005 = """| REP-005 | global-active device (GAD / Active-Active Metro) | Conditional (GAD License Required; CCI User Guide references GAD for VSP 5000) | CCI 01-89-03 / REST API v1 | global-active device | Dual arrays, Quorum Disk / e-Quorum, VSM | `raidcom add quorum -quorum_id <qid> -ldev_id <ldev#>`, `raidcom get quorum [-quorum_id <qid>]`, `raidcom replace quorum -quorum_id <qid>`, `paircreate -g <grp> -d <dev> -fq [-m <mode>]`, `pairsplit -g <grp> -IH<inst>`, `raidcom add/modify remote_copy_pair -remote_copy_type gad` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs` (type: `GAD`), `POST/DELETE .../remote-mirror-copypairs`, `GET/POST/DELETE .../quorum-disks` (Family Verified) | **No** — CCI command syntax and REST endpoints verified only. Complete quorum arbitration, I/O path switching, suspend/resume behavior, and 3DC combination rules require GAD User Guide. | Quorum SIM | CCI Cmd Ref p. 14-80, 505-507, 522-540; CCI User Guide p. 11, 262-267; REST API Ref p. 123 |"""

new_rep005 = """| REP-005 | global-active device (GAD / Active-Active Metro) | VSP 5000 Family Verified (Includes VSP 5600; GAD License Required) | SVOS 9.8.7 / CCI 01-89-03 / REST API v1 | global-active device, Dynamic Provisioning, Universal Volume Manager (if external quorum used) | Dual arrays, Quorum Disk / e-Quorum, Virtual Storage Machine (VSM), FC/10G iSCSI remote paths | `paircreate -g <grp> -d <dev> -vl -jq <qid> [-fg never <CTG_ID>]`, `pairsplit -g <grp> -d <dev> -r/-RS/-S/-SF/-SFV/-RF/-RFV/-iomd`, `pairresync -g <grp> -d <dev> [-swaps]`, `pairdisplay -g <grp> -fxce`, `raidcom add/modify/get quorum`, `raidcom modify ldev -quorum_enable`, `raidcom map/unmap resource` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs` (type: `GAD`), `POST .../remote-mirror-copypairs`, `DELETE .../remote-mirror-copypairs/{copypairId}`, `POST .../remote-mirror-copypairs/{copypairId}/actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/takeover/invoke`, `GET/POST/DELETE .../virtual-storage-machines` (Family Verified) | **Yes** — GAD product behavior, VSM virtualization, Quorum Disk mechanics (external UVM volume, iSCSI server, cloud Azure, no-volume virtual quorum), Quorum arbitration and 5-second stoppage detection, race condition resolution (first write I/O), pair lifecycle states (`SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS`), decoupled I/O modes (`Mirror (RL)` [L/M], `Local` [L/L], `Block` [B/B]), consistency groups (max 1,024 CTGs on VSP 5000, 8,192 pairs per CTG), pair limits (max 65,280 pairs), 3DC Delta Resync configurations (GAD+UR), ALUA preferred/nonpreferred path integration, CCI CLI commands, REST API endpoints, Service Information Messages (SIMs `2180xx`, `21D0xx`, `21D2xx`, `DD0xyy..DD3xyy`, `DEE0zz`, `DEF0xx`), and comprehensive SSB1/SSB2 error codes (`2E31`/`B901` + `FC01..FC7E`, `B90A`/`B928`, `B912`/`B96D`) verified from `MK-98RD9024-19`. | Quorum SIMs (`21D0xx`, `DEF0xx`, `DEE0zz`, `EF5xyy`), Path SIMs (`2180xx`, `DD0xyy`), Volume SIMs (`DD1xyy`, `DD2xyy`, `DD3xyy`) | Global Active Device User Guide MK-98RD9024-19, p. 2-56, 111-120, 143, 180-185, 239-246, 585-616; CCI Cmd Ref p. 14-80, 505-507, 522-540; REST API Ref p. 123 |"""

if old_rep005 in content:
    content = content.replace(old_rep005, new_rep005)
    print("Updated REP-005 table row")

# 4. Append Section 5.3: Global-Active Device (GAD) State Engine & Rules
gad_section = """
### 5.3 Global-Active Device (GAD) State Engine, Behavioral Architecture & Operational Rules (Verified against MK-98RD9024-19)

#### A. Rule Classification & Source-Page Evidence
Global-Active Device (GAD) provides active-active synchronous remote replication across two VSP storage systems, presenting paired volumes (P-VOL and S-VOL) with the identical virtual LDEV number and storage identity via a Virtual Storage Machine (VSM). Both primary and secondary storage systems accept concurrent host read and write operations.

| Category / Component | Verified Documented Behavior | Source / Page |
|---|---|---|
| **Virtual Storage Machine (VSM)** | Configured in secondary storage system with identical model and serial number as primary storage system. GAD P-VOL and S-VOL share the identical Virtual LDEV ID. Host discovers both volumes as paths to the identical LUN. | p. 2-5, 48-49 |
| **Quorum Disk Architecture** | External storage volume (or iSCSI server / Azure virtual server) connected to both primary and secondary systems via Universal Volume Manager (UVM). Acts as independent witness and tiebreaker for path failures and split-brain resolution. Up to 32 quorum disks per array (Quorum IDs `0` to `31`). Quorum disk without volume (virtual quorum / no LDEV) supported for temporary migration. | p. 4-5, 22-29, 49-50 |
| **Consistency Groups (CTGs)** | Up to 1,024 CTGs (CTG IDs `0` to `1023` on VSP 5000 series). Up to 8,192 pairs per CTG. All pairs in a single CTG must use the same Quorum Disk ID and reside on the same VSM. Up to 1,024 GAD groups allowed per Quorum Disk. | p. 50, 115, 616 |
| **Volume Limits & Types** | Supported: DP-VOL (Dynamic Provisioning / Tiering / active flash), Internal Volumes, External Volumes. Prohibited: Pool volumes, DSDVs, TI S-VOLs, TrueCopy pairs, UR S-VOLs, Command Devices. OPEN-V emulation. Size: 46.875 MB to 256 TB DP-VOL (P-VOL and S-VOL must be exactly equal in size). Maximum GAD pairs: 65,280 (internal with no quorum volume), 65,279 (internal with 1 quorum volume), 63,231 (DP-VOLs / external volumes). | p. 47-54 |
| **Remote Paths & Path Groups** | Up to 256 path groups per storage system (IDs `0` to `255`); max 8 remote paths per path group. FC and 10-Gbps iSCSI supported (25-Gbps iSCSI and NVMe-oF remote data paths NOT supported). | p. 46, 616 |
| **Decoupled I/O Modes** | Volume access is governed by I/O mode independent of pair status: `Mirror (RL)` (CCI: `L/M` - Read Local, Write Mirrored), `Local` (CCI: `L/L` - Read Local, Write Local), and `Block` (CCI: `B/B` - Read/Write Rejected with illegal request / LU undefined). | p. 16-19 |
| **Quorum Arbitration & 5s Window** | When remote paths disconnect, primary writes communication stoppage to Quorum Disk. Secondary detects stoppage, sets S-VOL to Block, and acknowledges via Quorum Disk. Primary detects ACK within 5 seconds and suspends pair to `PSUE (Local)`. If ACK not detected within 5 seconds, primary unilaterally suspends pair and continues host I/O. If simultaneous stoppage writes occur, the array receiving the first write I/O wins arbitration. | p. 22-28 |
| **Read Response Guaranteed Time** | Parameter range: 2 to 45 seconds (Default: 40 seconds). Configured via `raidcom modify quorum -timeout <sec>`. Must be >= 25s (or greater than RIO MIH timer) to prevent premature pair suspension during transient MP/path glitches. | p. 28, 614 |
| **VSP 5600 Direct Connectivity** | VSP 5200 and VSP 5600 connectivity to remote systems requires microcode `90-08-02-xx/xx` or later. NVMe-oF host-attached pair volumes supported on VSP 5000 with microcode `90-09-21-xx/xx` or later. Capacity expansion while keeping pair status supported on VSP 5000 with microcode `90-04-04-00/00` or later. | p. 43, 55 |

#### B. State Separation Matrix
GAD state architecture strictly separates **Pair Status** from **I/O Mode**:

| State Domain | Documented States & Values | Functional Semantics | Source / Page |
|---|---|---|---|
| **HDvM - SN Pair Status** | `SMPL`, `COPY` (INIT/COPY), `PAIR`, `PSUS`, `PSUE`, `SSUS`, `SSWS` | GUI-level volume pair synchronization status. | p. 14-18 |
| **CCI Pair Status** | `SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS` | CLI-level volume pair synchronization status reported by `pairdisplay`. | p. 14-18 |
| **I/O Mode (HDvM - SN)** | `Mirror (RL)`, `Local`, `Block` | Volume host access mode determining read/write routing. | p. 16-17 |
| **I/O Mode (CCI)** | `L/M` (Local Read / Mirror Write), `L/L` (Local Read / Local Write), `B/B` (Block Read / Block Write) | CCI representation of volume I/O processing mode. | p. 16-17 |
| **Suspend Type** | `Primary Volume by Operator`, `Secondary Volume by Operator`, `by MCU`, `by RCU`, `Secondary Volume Failure`, `MCU IMPL`, `Initial Copy Failed` | Suspend trigger recorded in storage memory (viewable in GUI View Pair Properties). | p. 15-16 |
| **Quorum Disk Status** | `Normal`, `Blocked`, `No Volume` | Health and connectivity state of the quorum witness disk. | p. 27-29 |

#### C. Complete Global-Active Device State Transition Matrix (14 Transitions)

| ID | From State (P-VOL / S-VOL) | To State (P-VOL / S-VOL) | Trigger / Operation | Host I/O Mode (P-VOL / S-VOL) | Behavioral Action & Rules | Source Page |
|---|---|---|---|---|---|---|
| **TR-GAD-01** | `SMPL` / `SMPL` | `COPY` / `COPY` | `paircreate -g <grp> -vl -jq <qid>` | P-VOL: `Mirror(RL)`<br>S-VOL: `Block` | Allocates virtual LDEV ID to S-VOL, assigns GAD reserve attribute, registers Quorum ID, starts background differential copy. | p. 15, 180-182 |
| **TR-GAD-02** | `COPY` / `COPY` | `PAIR` / `PAIR` | Initial copy completes (100% sync) | P-VOL: `Mirror(RL)`<br>S-VOL: `Mirror(RL)` | Transitions to active-active. S-VOL I/O mode changes from Block to Mirror(RL). Both sides accept concurrent host I/O. | p. 15, 18 |
| **TR-GAD-03** | `PAIR` / `PAIR` | `PSUS` / `SSUS` | `pairsplit -r` (P-VOL split from primary) | P-VOL: `Local`<br>S-VOL: `Block` | User split from primary. P-VOL remains Local; S-VOL changes to Block. Primary tracks delta updates in bitmap. | p. 15, 18, 610 |
| **TR-GAD-04** | `PAIR` / `PAIR` | `PSUS` / `SSWS` | `pairsplit -RS` (S-VOL split from secondary) | P-VOL: `Block`<br>S-VOL: `Local` | User split from secondary. S-VOL changes to Local (SSWS); P-VOL changes to Block. Secondary tracks delta updates. | p. 15, 18, 610 |
| **TR-GAD-05** | `PAIR` / `PAIR` | `PSUE` / `PSUE` | Remote path loss + Quorum arbitration won by Primary | P-VOL: `Local`<br>S-VOL: `Block` | Primary writes communication stoppage to Quorum Disk within 5s; Secondary detects stoppage, transitions S-VOL to Block; Primary suspends to PSUE (Local). | p. 18, 22-27 |
| **TR-GAD-06** | `PAIR` / `PAIR` | `PSUE` / `SSWS` | Remote path loss + Primary array fails / Secondary wins Quorum | P-VOL: `Block` (or Down)<br>S-VOL: `Local` | Secondary detects primary stoppage via Quorum Disk; transitions S-VOL to SSWS (Local); host I/O fails over to S-VOL. | p. 18, 22-27 |
| **TR-GAD-07** | `PAIR` / `PAIR` | `PSUE` / `PSUE` | Simultaneous loss of Remote Paths AND Quorum Disk | P-VOL: `Block`<br>S-VOL: `Block` | Split-brain prevention: Neither system can confirm counterpart status; both volumes transition to Block to protect data integrity. | p. 25-28 |
| **TR-GAD-08** | `COPY` / `COPY` | `PSUE` / `PSUE` | Hardware/path failure during initial copy | P-VOL: `Local`<br>S-VOL: `Block` | Initial copy aborted; suspend type marked Initial Copy Failed; requires pair deletion and re-creation. | p. 16, 18 |
| **TR-GAD-09** | `PSUS` / `SSUS` | `COPY` -> `PAIR` | `pairresync` (from primary site) | P-VOL: `Mirror(RL)`<br>S-VOL: `Block` -> `Mirror(RL)` | Resynchronizes differential delta bitmap from P-VOL to S-VOL; reaches PAIR on completion. | p. 15, 18, 610 |
| **TR-GAD-10** | `PSUS` / `SSWS` | `COPY` -> `PAIR` (Reversed) | `pairresync -swaps` (from secondary site) | P-VOL: `Block` -> `Mirror(RL)`<br>S-VOL: `Mirror(RL)` | Reverse swap resynchronization: copies delta from S-VOL (new P-VOL) back to old P-VOL (new S-VOL), restoring active-active PAIR. | p. 15, 18, 610 |
| **TR-GAD-11** | `PAIR` / `PAIR` | `SMPL` / `SMPL` | `pairsplit -S` (Delete from primary site) | P-VOL: `Normal`<br>S-VOL: `Normal` | Deletes GAD pair relationship; unmaps virtual LDEV ID from S-VOL; GAD reserve attribute remains on S-VOL. | p. 15, 611 |
| **TR-GAD-12** | `PSUS` / `SSUS` | `SMPL` / `SMPL` | `pairsplit -S` (Delete suspended pair) | P-VOL: `Normal`<br>S-VOL: `Normal` | Releases pair metadata on both arrays and clears tracking bitmaps. | p. 15, 611 |
| **TR-GAD-13** | `PSUE` / `PSUE` (Block) | `SMPL` / `SMPL` | `pairsplit -SFV` / `pairsplit -SF` (Forced delete) | P-VOL: `Normal`<br>S-VOL: `Normal` | Forcibly deletes pair when counterpart array is unreachable and I/O mode is Block. `-SFV` enables volume access; `-SF` disables volume access. | p. 611, 614 |
| **TR-GAD-14** | `PSUS` / `PSUE` | `PSUS` / `PSUE` | `pairsplit -iomd {local\|block}` | Target volume: `Local` or `Block` | Forcibly modifies volume I/O mode on suspended GAD pair to allow emergency host recovery. | p. 615 |

#### D. GAD 3DC Delta Resync (GAD + UR) Topologies
- Spans 4 sites: GAD Primary Site, GAD Secondary Site, Quorum Site, and UR Remote Secondary Site (`p. 184-185`).
- GAD P-VOL is paired with GAD S-VOL (active-active metro synchronous).
- GAD P-VOL is paired with UR S-VOL at the remote site (asynchronous copy).
- GAD S-VOL is paired with UR S-VOL as a **Delta Resync Standby Pair** (`HOLD` / `PJNS`).
- If GAD Primary fails: GAD S-VOL takes over host I/O (`SSWS` / `Local`), and the standby Delta Resync pair executes a fast differential resynchronization to the remote UR site without requiring a full copy (`p. 184, 220-223`).

#### E. Documented Service Information Messages (SIMs)
- **Quorum & External SIMs**: `21D0xx` (External path blocked), `21D2xx` (External path timeout), `DEE0zz` (Quorum disk restore), `DEF0xx` (Quorum disk blocked), `EF5xyy` (Quorum write error), `FF5xyy` (Quorum read error), `EFD000` (External device blocked).
- **Remote Path SIMs**: `2180xx` (Remote path blocked), `DD0xyy` (GAD suspended due to remote path error).
- **Volume & Internal SIMs**: `DD1xyy` (GAD suspended due to volume error), `DD2xyy` (GAD suspended due to internal error), `DD3xyy` (P-VOL inconsistent with S-VOL), `3A0xyy` (Microcode error), `620xxx`/`622xxx`/`62axxx` (DP Pool warning/depletion), `DB8xxx..DBBxxx` / `DFAxxx..DFBxxx` / `EF8xxx..EF9xxx` (LDEV blockade).

#### F. Important SSB1 / SSB2 Error Codes Table
| Error Code (SSB1) | Error Code (SSB2) | Target Command | Documented Precondition / Root Cause | Source Page |
|---|---|---|---|---|
| `2E31` / `B901` | `FC01` | `paircreate` | Specified volume is not an LDEV for which a GAD pair can be created (unsupported volume type/pool). | p. 585 |
| `2E31` / `B901` | `FC03` | `paircreate` | Capacity of the primary volume and secondary volume is not identical. | p. 585 |
| `2E31` / `B901` | `FC04` | `paircreate` | Specified LDEV ID is out of allowable range. | p. 585 |
| `2E31` / `B901` | `FC05` | `paircreate` | Specified mirror ID is out of range (must be 0..3). | p. 585 |
| `2E31` / `B901` | `FC06` | `paircreate` | Specified volume is already paired with another replication volume. | p. 585 |
| `2E31` / `B901` | `FC07` | `paircreate` | Specified volume is in use by another conflicting software feature (e.g. DSDV, TC pair). | p. 586 |
| `2E31` / `B901` | `FC08` | `paircreate` | Remote connection path is not configured or in abnormal state. | p. 586 |
| `2E31` / `B901` | `FC0B` | `paircreate` | Global-Active Device software license is not installed or enabled. | p. 586 |
| `2E31` / `B901` | `FC0C` | `paircreate` | Required Shared Memory for operating Global-Active Device is not installed. | p. 586 |
| `2E31` / `B901` | `FC11` | `paircreate` | Virtual LDEV ID conflict: same virtual LDEV ID already exists in secondary resource group. | p. 587 |
| `2E31` / `B901` | `FC13` | `paircreate` | Specified volume is not a valid DP-VOL or has unsupported emulation type. | p. 587 |
| `2E31` / `B901` | `FC22` | `paircreate` | Quorum disk ID is invalid or out of range (must be 0..31). | p. 588 |
| `2E31` / `B901` | `FC28` | `paircreate` | Mirror count for single volume depleted, or 2 GAD mirrors already exist on volume. | p. 601 |
| `2E31` / `B901` | `FC29` | `paircreate` | Counterpart volume mirror count depleted or already registered in conflicting namespace. | p. 601 |
| `2E31` / `B901` | `FC2A` | `paircreate` | Storage system is executing internal configuration change or table lock. | p. 601 |
| `2E31` / `B901` | `FC30` | `pairresync` | Resync rejected: P-VOL not in PSUS/PSUE, P-VOL I/O mode is Block, or S-VOL not Block. | p. 602 |
| `2E31` / `B901` | `FC31` | `pairresync -swaps` | Swap resync rejected: S-VOL not in SSWS, S-VOL I/O mode is Block, or P-VOL not SSUS/PSUE. | p. 602 |
| `2E31` / `B901` | `FC32` | `pairresync` | CTG mismatch: CTG ID specified for non-CTG volume, or omitted for CTG volume. | p. 602 |
| `2E31` / `B901` | `FC33` | `pairresync` | Cannot resynchronize because capacity of P-VOL and S-VOL is not identical. | p. 602 |
| `2E31` / `B901` | `FC38` | `pairsplit` | Suspend rejected: primary suspend directed at S-VOL, secondary suspend directed at P-VOL, or status not PAIR/COPY. | p. 602 |
| `2E31` / `B901` | `FC39` | `pairsplit` | Suspend rejected on counterpart volume due to status or role mismatch. | p. 603 |
| `2E31` / `B901` | `FC3A` | `pairsplit` | Suspend rejected due to consistency group ID specification mismatch. | p. 603 |
| `2E31` / `B901` | `FC40` | `pairsplit -S` | Delete rejected: volume status not PSUS/SSUS/SSWS/PSUE, I/O mode not Local, or shared with UR. | p. 603 |
| `2E31` / `B901` | `FC41` | `pairsplit -S` | Delete rejected: counterpart volume status not PSUS/SSUS/SSWS/PSUE, I/O mode not Block, or shared with UR. | p. 603 |
| `2E31` / `B901` | `FC44` | `raidcom unmap` | Delete virtual LDEV ID rejected because volume is target of Non-Disruptive Migration (NDM). | p. 603 |
| `2E31` / `B901` | `FC49` | `pairsplit -iomd` | Cannot change I/O mode: specified volume is not a GAD pair volume. | p. 603 |
| `2E31` / `B901` | `FC4A` | `pairsplit -iomd` | Cannot change I/O mode: pair is not in suspended status. | p. 603 |
| `2E31` / `B901` | `FC7E` | `paircreate` / `resync` | Quorum disk status error: Quorum ID out of range, quorum not created, quorum blocked, or external path error. | p. 604 |
| `B90A` | `B928` | `pairsplit` / `resync` | Command rejected because volume status is `SMPL`. | p. 604 |
| `B912` | `B96D` | `pairsplit` / `resync` | Command rejected because volume status is `SMPL`. | p. 604 |
"""

# Insert gad_section right before Section 6
sec6_marker = "## 6. Security, User Roles & Audit Logging"
if sec6_marker in content:
    content = content.replace(sec6_marker, gad_section.strip() + "\n\n---\n\n" + sec6_marker)
    print("Inserted Section 5.3 before Section 6")

with open('docs/CAPABILITY_MATRIX.md', 'w', encoding='utf-8') as f:
    f.write(content)

print("CAPABILITY_MATRIX.md successfully updated with GAD Section 5.3!")
