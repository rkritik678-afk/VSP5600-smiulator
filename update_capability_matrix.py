with open('docs/CAPABILITY_MATRIX.md', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update Document Metadata Header
old_header_src = """> 6. *Hitachi TrueCopy® User Guide*, Doc No. `MK-98RD9022-08`, SVOS `9.6.0` (Rev 08 / Last updated: 2023-10-30)."""

new_header_src = """> 6. *Hitachi TrueCopy® User Guide*, Doc No. `MK-98RD9022-08`, SVOS `9.6.0` (Rev 08 / Last updated: 2023-10-30).
> 7. *Universal Replicator User Guide*, Doc No. `MK-98RD9023-17`, SVOS `9.8.6` (Rev 17 / Publication date: 2023-10-30; Generated: 2026-10-07)."""

# 2. Update Replication Section Header Callout
old_rep_callout = """> **REPLICATION VERIFICATION STATUS**:
> - **TrueCopy (REP-003)**: **Product Behavior, State Machine, Fence Levels, CTG Rules, Error Codes, and Limits FULLY VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`.
> - **ShadowImage (REP-001), Thin Image (REP-002), Universal Replicator (REP-004), global-active device (REP-005)**: CCI command syntax and REST endpoints verified; complete product behavior, pair limits, consistency group rules, and error/recovery semantics remain pending their dedicated guides."""

new_rep_callout = """> **REPLICATION VERIFICATION STATUS**:
> - **TrueCopy (REP-003)**: **Product Behavior, State Machine, Fence Levels, CTG Rules, Error Codes, and Limits FULLY VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`.
> - **Universal Replicator (REP-004)**: **Product Behavior, State Machine, Master/Restore Journals, RIO Pull Architecture, Inflow Control, Overflow Watch, Failure Semantics, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Universal Replicator User Guide `MK-98RD9023-17`.
> - **ShadowImage (REP-001), Thin Image (REP-002), global-active device (REP-005)**: CCI command syntax and REST endpoints verified; complete product behavior, pair limits, consistency group rules, and error/recovery semantics remain pending their dedicated guides."""

# 3. Update REP-004 row in replication table
old_rep004_row = """| REP-004 | Universal Replicator (UR) Replication Lifecycle & State Machine | VSP 5000 Family Verified (Detailed REST API & CCI Command Reference cover VSP 5000) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | Universal Replicator License (MCU & RCU) | Remote FC/iSCSI Ports & Extenders | `paircreate -g <grp> -d <dev> -vl -m <mirror> [-nocopy]`, `pairsplit -g <grp> -d <dev> [-m <mirror>] [-rw] [-P]`, `pairresync -g <grp> -d <dev> [-m <mirror>] [-swaps]`, `pairdisplay -g <grp> -fcxe`, `horctakeover -g <grp> -d <dev> [-swaps]`, `raidcom add/modify/get/delete journal` | `POST /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs` (`copyType`: `"UR"`), `GET .../remote-mirror-copypairs`, `POST .../actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/takeover/invoke`, `DELETE .../remote-mirror-copypairs/{id}`, `POST/GET/PATCH/DELETE .../journals` | Asynchronous remote replication via journal groups and disk-to-disk delta consistency. Product behavior verified in Stage 6. | Max UR pairs: 65,280. Max journals: 256. | REST API Ref p. 122-123, 210-420; CCI Cmd Ref p. 110-235, 340-435 |"""

new_rep004_row = """| REP-004 | Universal Replicator (UR) Replication Lifecycle, Journal Architecture & State Machine | VSP 5000 Family Verified / VSP 5600 Explicitly Verified for Peer Connectivity (MK-98RD9023-17 p. 27, 58) | SVOS 9.8.6 / CCI 01-89-03 / REST API v1 (DKCMAIN Baseline TBD; Feature-specific DKCMAIN verified) | Universal Replicator License (MCU & RCU), TrueCopy prerequisite, Dynamic Provisioning (for JNL DP-VOLs) | Remote FC or 10-Gbps iSCSI Ports & Extenders (RIO support required) | `paircreate -g <grp> -d <dev> -vl -m <mirror> [-nocopy] [-f <fence>]`, `pairsplit -g <grp> -d <dev> [-m <mirror>] [-rw] [-P] [-t <sec>]`, `pairresync -g <grp> -d <dev> [-m <mirror>] [-swaps]`, `pairdisplay -g <grp> -d <dev> -fcxe`, `horctakeover -g <grp> -d <dev> [-swaps]`, `raidcom add/modify/get/delete journal`, `raidcom add/delete rcu`, `raidcom add/delete rcu_path` | `POST /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs` (`copyType`: `"UR"`), `GET .../remote-mirror-copypairs`, `GET .../remote-mirror-copypairs/{id}`, `POST .../actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/takeover/invoke`, `DELETE .../remote-mirror-copypairs/{id}`, `POST/GET/PATCH/DELETE .../journals`, `POST/GET/DELETE .../remote-storages` | Asynchronous remote replication via Master/Restore journals and Remote I/O (RIO) pull architecture. Fully verified state machine (`SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `SSUS`, `PSUE`, `PFUS`, `SSWS`, `HOLD`, `HOLDING`, `HLDE`), Inflow Control (80% throttle trigger), Data Overflow Watch (0-600s), Path Watch Time (1m-30d), split modes (Flush vs Purge), failure semantics, and limits. | Max UR pairs: 65,280. Max journals: 256. Max data VOLs per journal: 16,384 (8,192 per mirror). Max 4 mirrors per JNL (0-3). Max 256 CTGs. 10 GB min / 256 TB max JNL-VOL DP-VOL size. | Universal Replicator User Guide MK-98RD9023-17; REST API Ref p. 122-123, 210-420; CCI Cmd Ref p. 110-235, 340-435 |"""

# 4. Universal Replicator Detailed Subsection 5.2
ur_section_5_2 = """
### 5.2 Universal Replicator (UR) State Engine, Journal Architecture & Operational Rules (Verified against MK-98RD9023-17)

#### A. Rule Classification & Source-Page Evidence
Universal Replicator (UR) provides asynchronous remote replication over Fibre Channel or 10-Gbps iSCSI connections. Data consistency across multiple volumes is maintained via Master and Restore journals using sequence numbers and Remote I/O (RIO) pull mechanics.

| Category / Component | Verified Documented Behavior | Source / Page |
|---|---|---|
| **MCU & RCU Roles** | MCU controls P-VOLs, host write processing, and creation of master journal records with write sequence numbers. RCU controls S-VOLs, issues Read-Journal commands via RIO to pull data from master journal to restore journal, and restores data to S-VOL in strict sequence order. Master journal data is discarded only after confirmed restore on S-VOL. | p. 2-5, 12 |
| **Journals & JNL-VOLs** | Up to 256 journals per array (JIDs `0` to `255`). Max 2 journal volumes per journal (1 Active + 1 Reserve spare). Journal volumes must be Dynamic Provisioning virtual volumes (DP-VOLs) with `OPEN-V` emulation. Size: 10 GB min (VSP 5000) / 256 TB max. | p. 6, 31-33, 51-52 |
| **Mirrors (Mirror IDs 0-3)** | Point-to-point association between a Master Journal and a Restore Journal is designated as a Mirror (IDs `0`, `1`, `2`, `3`). Up to 4 mirrors per journal. Max 8,192 data volumes per mirror (16,384 data volumes per journal). | p. 6, 32, 52 |
| **Consistency Groups (CTGs)** | Up to 256 CTGs (IDs `0` to `255`). Preserves transactional write consistency across multiple journals and up to 4 primary/secondary storage arrays. Up to 8,192 pairs per CCI CTG (recommended <= 4,096). | p. 9-10, 34 |
| **Remote Paths & Path Groups** | Max 64 path groups per storage system (IDs `0` to `255`); max 8 remote paths per path group; max 2 path groups per port. FC and 10-Gbps iSCSI supported (cannot mix protocols in same path group). 25-Gbps iSCSI and NVMe-oF remote data paths are explicitly NOT supported. | p. 4, 9, 30, 76-79 |
| **Host NVMe-oF Target Support** | VSP 5000 series with DKCMAIN `90-08-21-XX` or later supports host connectivity via NVMe-oF target ports. Pair operations must use CCI (dummy LUs). | p. 4, 11, 29, 31 |
| **VSP 5600 Direct Connectivity** | VSP 5200/5600 can connect to VSP 5000 series (`90-08-01-xx/xx`+), VSP G1000/G1500/F1500 (`80-06-87-xx/xx`+), VSP E590/E790/E990 (`93-05-93-xx/xx`+), VSP E1090 (`93-06-22-x0/00`+ with DKCMAIN `90-08-22-00/00`+), VSP G/F midrange (`88-08-08-xx/xx`+ with DKCMAIN `90-08-61-xx/xx`+), and VSP G600 (`83-05-48-xx`+ with DKCMAIN `90-08-24-xx/xx`+ on VSP 5600). Supports LU numbers 0-4095 across all microcode versions (`DKCMAIN Any`). | p. 27, 58 |

#### B. State Separation Matrix
To prevent over-simplified combined state abstractions, Universal Replicator states are strictly separated into their documented domains:

| State Domain | Documented States & Values | Functional Semantics | Source / Page |
|---|---|---|---|
| **HDvM - SN Pair Status** | *(Unpaired)*, `COPY`, `PAIR`, `PSUS`, `PSUE`, `Suspending`, `Deleting`, `HOLD`, `HOLDING`, `HLDE` | GUI-level synchronization state of volume pair. | p. 14-18 |
| **CCI Pair Status** | `SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `SSUS`, `PSUE`, `PFUS`, `SSWS` | CLI-level synchronization state reported by `pairdisplay`. | p. 14-18 |
| **P-VOL State** | Normal, Suspended (PSUS), Error Suspended (PSUE), Blocked, Read-Only (on SSWS takeover) | Local primary volume operational condition. | p. 14-22 |
| **S-VOL State** | Read-Only (Normal), Read/Write (SSWS / S-VOL Write enabled), Suspended (SSUS), Error Suspended (PSUE/SSWS) | Secondary volume operational condition and host access permission. | p. 14-22 |
| **Mirror Status (HDvM - SN)** | `Initial`, `Active`, `Active (Warning)`, `HaltAccept`, `Halting`, `Halt`, `Stopping`, `Stopped`, `Hold`, `Holding`, `Hold(Failure)` | Operational lifecycle state of the mirror relationship between master and restore journals. | p. 154-155 |
| **Journal Status (CCI / `raidcom`)** | `PJNN` (Master Normal), `SJNN` (Restore Normal), `PJSN` (Master Split), `SJSN` (Restore Split), `PJNF` (Master Full), `SJNF` (Restore Full), `PJSF` (Master Full Split), `SJSF` (Restore Full Split), `PJSE` (Master Error Split), `SJSE` (Restore Error Split), `PJNS` (Master Delta Resync Normal), `SJNS` (Restore Delta Resync Normal), `PJES` (Master Delta Resync Error), `SJES` (Restore Delta Resync Error) | Low-level journal operational state reported in `raidcom get journal` (`JNLS`). | p. 155-156, 297 |
| **S-VOL Consistency Status** | `Mirror` (Consistency guaranteed across mirror; valid for DR), `Volume` (Only individual pair split/suspended; not consistent across mirror) | Consistency status displayed on secondary array. | p. 20-21 |
| **Host-Access State** | P-VOL: `Read/Write` (Normal), `Read Only` (Post-Takeover); S-VOL: `Read Only` (Default), `Read/Write` (Split with S-VOL Write / Post-Takeover SSWS) | Host SCSI/NVMe read/write access permissions. | p. 14-18 |

#### C. Universal Replicator State Transition Matrix (13 Transitions)

| ID | From State | To State | Trigger / Operation | Host I/O Behavior | P-VOL State | S-VOL State | Mirror State | Journal State | Recovery / Next Step | Source / Page |
|---|---|---|---|---|---|---|---|---|---|---|
| **TR-UR-01** | `SMPL` | `COPY` | `paircreate` / `Create UR Pairs` | Normal host writes to P-VOL | Normal (streaming base data) | Accepts base copy | `Active` | `PJNN` / `SJNN` | Wait for initial copy completion | p. 14, 94-97 |
| **TR-UR-02** | `COPY` | `PAIR` | Initial copy completion (100%) | Normal host writes to P-VOL | Normal journal obtain | Restores journals in sequence | `Active` | `PJNN` / `SJNN` | System in normal synchronized state | p. 14, 154 |
| **TR-UR-03** | `PAIR` | `PFUL` | Master journal utilization > 80% | Host writes throttled if Inflow Control = Yes | Normal logging (throttled writes) | Restores journals | `Active` | `PJNF` / `SJNN` | Increase bandwidth / JNL size | p. 14, 17, 294 |
| **TR-UR-04** | `PFUL` | `PAIR` | Master journal utilization < 80% | Normal write latency restored | Normal logging | Restores journals | `Active` | `PJNN` / `SJNN` | Normal operation continues | p. 14, 17 |
| **TR-UR-05** | `PAIR`/`COPY` | `Suspending` -> `PSUS`/`SSUS` | `pairsplit` (Flush mode) | Normal host writes to P-VOL | Drains master JNL; stops JNL obtain | Drains restore JNL to S-VOL | `Halting` -> `Stopped` | `PJSN` / `SJSN` | `pairresync` to resume | p. 8, 15, 19, 98-100 |
| **TR-UR-06** | `PAIR`/`COPY` | `PSUS`/`SSUS` | `pairsplit -P` (Purge mode) | Normal host writes to P-VOL | Stops JNL obtain; marks track bitmap | Discards un-restored JNLs; marks S-VOL bitmap | `Stopped` | `PJSN` / `SJSN` | `pairresync` merges bitmaps | p. 8, 15, 19-20 |
| **TR-UR-07** | `PAIR`/`COPY` | `PSUE`/`SSWS` | Link loss, hardware error, or timeout | P-VOL continues writes; S-VOL write rejected | Stops JNL obtain; tracks changes in track bitmap | Stops restore; marks S-VOL bitmap | `Stopped` | `PJSE` / `SJSE` | Fix error; run `pairresync` | p. 15, 21-22, 292 |
| **TR-UR-08** | `PFUL`/`PAIR` | `PFUS`/`PSUE` | Journal reaches 100% & Overflow Watch expires | P-VOL continues writes; S-VOL write rejected | Stops JNL obtain; marks track bitmap | Discards un-restored JNLs | `Stopped` | `PJSF` / `SJSF` | Expand JNL pool; run `pairresync` | p. 17, 20, 161, 297 |
| **TR-UR-09** | `PSUS`/`PSUE`/`PFUS` | `COPY` -> `PAIR` | `pairresync` / `Resync Pairs` | Normal host writes to P-VOL | Merges bitmaps; transfers differential tracks | Applies differential tracks | `Active` | `PJNN` / `SJNN` | Reaches `PAIR` once copied | p. 14, 22, 100-103 |
| **TR-UR-10** | `PSUS`/`SSUS`/`PSUE` | `SSWS` | `horctakeover` / `pairsplit -RS` (Takeover at RCU) | Secondary host takes over write workload | Read Only (Target) | Read/Write (Source) | `Stopped` | Restore swapped to Master | Reverse resync (`pairresync -swaps`) | p. 17-18, 210-213 |
| **TR-UR-11** | `SSWS` | `PAIR` (Reversed) | `pairresync -swaps` (Reverse Resync) | Secondary host writes to new P-VOL | New S-VOL (Read Only) | New P-VOL (Read/Write) | `Active` | Reverse JNL stream active | Failback when primary restored | p. 18, 210-213, 228-231 |
| **TR-UR-12** | Any state | `Deleting` -> `SMPL` | `pairsplit -S` / `Delete Pairs` (Normal mode) | Normal host writes to volume | Removes pair bindings; clears bitmaps | Unpairs S-VOL | `Initial` | Master/Restore JNLs cleared | Re-pair or delete journal | p. 9, 16, 104-105 |
| **TR-UR-13** | `PSUE`/Blocked | `SMPL` | `pairsplit -S -f` / `Force Delete Pairs` | Local volume continues I/O | Forcibly removes local pair metadata | Forcibly removes local pair metadata | `Initial` | Local JNL entries cleared | Mandatory 5-min cooldown | p. 9, 104-105, 403 |

#### D. Journal Behavior, Utilization, Inflow Control & Overflow Watch
1. **Inflow Control**:
   - `Enable` / `Disable` (Default: `Disable`).
   - When enabled, if master journal utilization exceeds **80%**, pair status changes to `PFUL` and host write responses are throttled (delayed) to prevent journal saturation.
2. **Data Overflow Watch**:
   - Range: `0` to `600` seconds (Default: `60` seconds).
   - When journal volume reaches **100%**, the system monitors for this duration while delaying host writes. If space clears within the window, normal replication continues; if timeout expires, pairs suspend (`PFUS`/`PSUE`/`PJSF`). Setting `0` disables Inflow Control.
3. **Cache Mode**:
   - `Enable` / `Disable` (Default: `Enable` on Restore JNL, `Disable` on Master JNL). Buffers restore journal data in cache memory; spills to journal volume only when cache is full.
4. **Path Watch Time**:
   - Range: `1` to `59` minutes, `1` to `23` hours, or `1` to `30` days (Default: `5 minutes`). Timer from physical path loss to automatic mirror suspension.
5. **Reserve Journal Volume**:
   - Spare JNL-VOL registered in journal; automatically engages if active JNL-VOL hits disk hardware failure or PIN data.

#### E. Multi-Array Topologies & Interactions
- **3DC Cascade (TC -> UR)**: Primary replicates synchronously to intermediate site (TC S-VOL / UR P-VOL), which replicates asynchronously to secondary UR site. Requires Remote Replication Extended license.
- **3DC Multi-Target Delta Resync (TC + UR)**: Primary replicates synchronously to TC S-VOL and asynchronously to UR S-VOL. TC S-VOL is paired with UR S-VOL as a standby Delta Resync pair (`HOLD` / `PJNS`). If restore journal utilization exceeds 70%, delta resync differential data is purged, requiring full copy fallback (`Entire Copy`).
- **GAD 3DC Delta Resync (GAD + UR)**: GAD active-active pair combined with UR remote replication and Quorum disk. If primary site fails, GAD S-VOL swaps to `SSWS` and triggers UR delta resync to distant secondary site.

#### F. Numerical Limits & Sizing Summary
- Maximum UR Pairs per System: **65,280** (VSP 5000 series).
- Maximum Journals per System: **256** (Journal IDs `0` to `255`).
- Maximum Journal Volumes per Journal: **2** (1 Active + 1 Reserve).
- Journal Volume Size: **10 GB min** (VSP 5000; 1.5 GB on VSP E series) to **256 TB max** (must be DP-VOL OPEN-V).
- Pair Volume Size: **46.875 MB** (96,000 blocks) to **256 TB max** (OPEN-V).
- Maximum Data Volumes per Journal: **16,384**; Maximum Data Volumes per Mirror: **8,192**.
- Maximum Mirrors per Journal: **4** (Mirror IDs `0` to `3`).
- Maximum Consistency Groups: **256** (CTG IDs `0` to `255`).
- Maximum Pairs per CCI CTG: **8,192** (Recommended: <= 4,096).
- Maximum Connected Remote Systems: **64**.
- Maximum Remote Paths per Path Group: **8** (Min: 1; 2+ recommended). Max Path Groups per System: **64**.
- Maximum Initial Copy Activities: **128** (Default: `64`). Copy Priority Range: **1 to 256** (Default: `32`).
- Forced Deletion Cooldown: **5 minutes** mandatory delay before recreating pairs in same journal.

#### G. Documented SIMs and SSB1/SSB2 Error Codes
- **Service SIM Codes**: `21 80` (Remote path blocked), `21 81` (Remote path restored), `dc 0x` (P-VOL suspended, path lost), `dc 1x` (MCU failure), `dc 2x` (RCU failure), `dc 4x` (Suspended at RCU), `dc 5x` (Released at RCU), `dc 6x` (S-VOL suspended, path lost), `dc 7x` (S-VOL failure), `dc 8x` (MCU Power OFF detected), `dc 9x` (Delta resync P-VOL suspended), `dc e0..e3` (M-JNL/R-JNL Meta/Data overflow > 80%), `dc f0..f3` (Read JNL interrupted 1m/5m), `d8 0x..d8 9x` (Pair lifecycle events).
- **Key SSB2 Error Codes**: `3703` (Connection timeout), `B901` (Command device / invalid mirror ID), `B9E0` (Forced delete rejected), `EAA1` (Pair does not exist), `EAA6` (License exceeded), `EAAB` (Invalid 3DC resync option), `EAB6`/`EAB8` (Bitmap unavailable), `EAB7`/`EAB9` (Extended shared memory missing), `EB2D` (UR shared memory missing), `EB30` (Invalid mirror ID), `EB4F` (Timer type mismatch), `EB50` (S-VOL invalid/protected), `EB51` (PIN data exists), `EB5E` (S-VOL already paired), `EB60` (Capacity mismatch), `EB61` (Invalid path), `EB66` (P-VOL Suspending retry required), `EB6E` (MCU UR license missing), `EB5F` (RCU UR license missing).

---
"""

content = content.replace(old_header_src, new_header_src)
content = content.replace(old_rep_callout, new_rep_callout)
content = content.replace(old_rep004_row, new_rep004_row)

pos_sec6 = content.find('## 6. Security')
if pos_sec6 != -1:
    content = content[:pos_sec6] + ur_section_5_2 + content[pos_sec6:]

with open('docs/CAPABILITY_MATRIX.md', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated docs/CAPABILITY_MATRIX.md successfully.")
