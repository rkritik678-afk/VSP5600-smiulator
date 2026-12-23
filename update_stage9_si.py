# update_stage9_si.py
import csv, os, sys

# 1. Update docs/SOURCES.md
sources_path = 'docs/SOURCES.md'
with open(sources_path, 'r', encoding='utf-8') as f:
    sources_content = f.read()

if 'MK-98RD9021-16' not in sources_content:
    new_source_entry = "| Replication | Hitachi ShadowImage® User Guide | `MK-98RD9021-16` | SVOS 9.8.6 | October 2023 | 182 | Official Hitachi Vantara User Guide for ShadowImage local replication on VSP 5000 Series (includes VSP 5600/5600H), covering local full copy mirroring, differential bitmaps, MU numbers (0..2), cascading, consistency groups, quick/steady split and restore, SOMs, and SSB codes. |\n"
    target_marker = "| Replication | Hitachi Thin Image User Guide |"
    if target_marker in sources_content:
        sources_content = sources_content.replace(target_marker, new_source_entry + target_marker)
    else:
        sources_content += "\n" + new_source_entry
    with open(sources_path, 'w', encoding='utf-8') as f:
        f.write(sources_content)
    print("Updated docs/SOURCES.md")

# 2. Update docs/VERSION.md
version_path = 'docs/VERSION.md'
with open(version_path, 'r', encoding='utf-8') as f:
    version_content = f.read()

if 'MK-98RD9021-16' not in version_content:
    si_version_doc = "| ShadowImage User Guide | `MK-98RD9021-16` | SVOS `9.8.6` | 2023-10-30 | Local Replication (ShadowImage / SIz) Architecture, MU 0..2, differential tables, CTGs (max 128), Quick/Steady Split & Restore, SOMs, SSB error codes |"
    ti_target = "| Thin Image User Guide |"
    if ti_target in version_content:
        version_content = version_content.replace(ti_target, si_version_doc + "\n" + ti_target)
    
    if "ShadowImage Feature-Specific Firmware" not in version_content:
        firmware_note = """
- **ShadowImage Feature-Specific Firmware Prerequisites (MK-98RD9021-16)**:
  - DP-VOL capacity expansion while maintaining pair status: `90-04-04-00/00 or later` on VSP 5000 Series (p. 89).
  - *Note: Universal DKCMAIN / SVP microcode baselines remain TBD per GAP-001.*
"""
        version_content += firmware_note
    with open(version_path, 'w', encoding='utf-8') as f:
        f.write(version_content)
    print("Updated docs/VERSION.md")

# 3. Update docs/GAPS.md
gaps_path = 'docs/GAPS.md'
with open(gaps_path, 'r', encoding='utf-8') as f:
    gaps_content = f.read()

gap003_old = "| GAP-003 | Replication | Detailed Replication Product Behavior & State Machines | TrueCopy synchronous replication product behavior"
if gap003_old in gaps_content:
    lines = gaps_content.split('\n')
    for idx, l in enumerate(lines):
        if l.startswith('| GAP-003 |'):
            lines[idx] = "| GAP-003 | Replication | Detailed Replication Product Behavior & State Machines | TrueCopy synchronous replication product behavior, state machine transitions (`SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS`), fence levels (`Never`, `Status`, `Data`), CTG consistency mechanisms (max 256 CTGs / CTG 127 S-VOL failure protection), copy pace, max initial copy activities, differential data tracking (track bitmaps), failover/takeover rules, and exact SSB1/SSB2 error codes are **VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`. Universal Replicator asynchronous remote replication architecture, MCU/RCU roles, RIO pull model, master/restore journals (max 256 JIDs), journal volume DP-VOL requirements (10GB min), mirror states, journal states (`PJNN..SJES`), pair states (`SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `SSUS`, `PSUE`, `PFUS`, `SSWS`, `HOLD`, `HOLDING`, `HLDE`), Inflow Control (80% throttle trigger), Data Overflow Watch (0-600s), Path Watch Time (1m-30d), split modes (Flush vs Purge), differential tracking, pair resync, site failover / takeover (`horctakeover`), pair limits (65,280 max), 3DC configurations, exact SSB error codes, and SIM reporting are **VERIFIED** from Universal Replicator User Guide `MK-98RD9023-17`. Global-Active Device (GAD) active-active synchronous replication architecture, VSM virtualization, Quorum Disk mechanics, Quorum arbitration, race condition resolution, pair lifecycle states (`SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS`), decoupled I/O modes (`Mirror (RL)` [L/M], `Local` [L/L], `Block` [B/B]), consistency groups (max 1,024 CTGs on VSP 5000, 8,192 pairs per CTG), pair limits (max 65,280 pairs), 3DC Delta Resync configurations (GAD+UR), ALUA preferred/nonpreferred path integration, CCI CLI commands (`paircreate -vl -jq`, `pairsplit`, `pairresync -swaps`), REST API endpoints, SIMs, and SSB error codes are **VERIFIED** from GAD User Guide `MK-98RD9024-19`. Thin Image / Thin Image Advanced (TI/TIA) copy-on-write snapshot/clone architecture, snapshot trees (up to 1,024 snapshots per P-VOL), pool requirements, V-VOL management metadata, pair states (`SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUS(SP)`, `COPY(RS-R)`, `PSUE`), reverse restore, pool depletion policies, multi-product sharing (SI, TC, UR, GAD), CCI CLI commands, REST endpoints, SIMs, and SSB1/SSB2 error codes are **VERIFIED** from Thin Image User Guide `MK-98RD9020-16`. ShadowImage (SI) local replication full-copy architecture, MU numbers (0..2 for L1, 1..2 for L2), 2-layer cascading, differential tables (256 KB slots / 20,448 slots per table), pair tables (up to 36 diff tables/pair table), DP-VOL > 4 TB Hierarchy Memory allocation, pair states (`SMPL`, `SMPL(PD)`, `COPY(PD)`/`COPY`, `PAIR`, `COPY(SP)`/`COPY`, `PSUS(SP)`/`PSUS`, `PSUS` [PSUS/SSUS], `COPY(RS)`/`COPY`, `COPY(RS-R)`/`RCPY`, `PSUE`), Quick Split vs Steady Split, Quick Restore vs Reverse Copy, consistency groups (max 128 CTGs, IDs 0..127, 8,192 pairs/CTG), copy multiplexing (SOM 23 max 504 pairs), copy pace (1..15), multi-product volume sharing, CCI CLI commands, REST API endpoints, SIMs (`603000`, `620xxx`, `622xxx`, `62Axxx`), and SSB1/SSB2 catalog (`2E31`/`B9A0` + `0C94..0C95`, `200D..20FC`, `22F6..22F9`, `2301..23EF`) are **VERIFIED** from ShadowImage User Guide `MK-98RD9021-16`. GAP-003 remains OPEN pending final project-wide cross-replication integration gate. | Open (TrueCopy, Universal Replicator, GAD, Thin Image, and ShadowImage Individual Verifications Complete; Cross-Replication Gate Pending) |"
            break
    with open(gaps_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print("Updated docs/GAPS.md")

# 4. Update docs/inventory/cci_commands.csv
cci_csv_path = 'docs/inventory/cci_commands.csv'
si_cci_rows = [
    ["paircreate", "ShadowImage", "paircreate -g <grp> -d <dev> -m grp|dontcare|manual [<MU#>] [-c <pace>] [-split] [-fq normal|quick]", "HORCM group, device name, MU# (0..2)", "-m, -c (1..15), -split, -fq (normal|quick)", "Pair synchronization initiated or split immediately", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 110, 111; CCI Cmd Ref p. 488-510", "Volumes unassigned (SMPL); matching capacity/emulation", "SMPL -> COPY(PD)/COPY -> PAIR (or PSUS if -split)", "VERIFIED", ""],
    ["pairsplit", "ShadowImage", "pairsplit -g <grp> -d <dev> [-m <MU#>] [-C <pace>] [-fq normal|quick]", "HORCM group, device name", "-m (0..2), -C (1..15), -fq (normal|quick)", "Pair split to point-in-time state", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 110, 111; CCI Cmd Ref p. 511-525", "Pair in PAIR status", "Steady: COPY(SP) -> PSUS; Quick: PSUS(SP) -> PSUS", "VERIFIED", ""],
    ["pairsplit -E", "ShadowImage", "pairsplit -g <grp> -d <dev> [-m <MU#>] -E", "HORCM group, device name, -E", "-m (0..2)", "Pair manually suspended", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 110; CCI Cmd Ref p. 511-525", "Pair in COPY, PAIR, or PSUS status", "Transitions to PSUE status; differential tracking active", "VERIFIED", ""],
    ["pairsplit -S", "ShadowImage", "pairsplit -g <grp> -d <dev> [-m <MU#>] -S", "HORCM group, device name, -S", "-m (0..2)", "Pair deleted; tables freed", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 110; CCI Cmd Ref p. 511-525", "Pair in PAIR, PSUS, or PSUE status (not PSUS(SP))", "SMPL(PD) -> SMPL; deallocates pair and differential tables", "VERIFIED", ""],
    ["pairresync", "ShadowImage", "pairresync -g <grp> -d <dev> [-m <MU#>] [-c <pace>] [-fq normal|quick]", "HORCM group, device name", "-m (0..2), -c (1..15), -fq (normal|quick)", "Differential resynchronization P-VOL -> S-VOL", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 110, 111; CCI Cmd Ref p. 526-545", "Pair in PSUS or PSUE status", "Normal: COPY(RS) -> PAIR; Quick: PAIR (background delta)", "VERIFIED", ""],
    ["pairresync -restore", "ShadowImage", "pairresync -g <grp> -d <dev> [-m <MU#>] [-c <pace>] [-fq normal|quick] -restore", "HORCM group, device name, -restore", "-m (0..2), -c (1..15), -fq (normal|quick)", "Reverse restore S-VOL -> P-VOL", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 110, 111; CCI Cmd Ref p. 526-545", "Pair in PSUS or PSUE status; P-VOL offline; L1 pair only", "Steady: COPY(RS-R) -> PAIR; Quick: PAIR (background reverse)", "VERIFIED", ""],
    ["pairresync -swaps", "ShadowImage", "pairresync -g <grp> -d <dev> [-m <MU#>] -swaps", "HORCM group, device name, -swaps", "-m (0..2)", "Swaps P-VOL and S-VOL roles and suspends pair", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 110, 178; CCI Cmd Ref p. 526-545", "Pair in PSUS or PSUE status; SOM 1 enabled", "Swaps P-VOL and S-VOL volume roles; pair remains in PSUS/PSUE", "VERIFIED", ""],
    ["pairdisplay", "ShadowImage", "pairdisplay -g <grp> -d <dev> [-m <MU#>] -fc", "HORCM group, device name", "-m (0..2), -fc, -v, -l", "Displays SI pair status, sync %, MU#, and volume details", "FAMILY-5000", "ShadowImage User Guide MK-98RD9021-16 p. 76, 82; CCI Cmd Ref p. 440-475", "HORCM instance running with valid configuration", "Returns pair state (PAIR, PSUS, COPY, RCPY, PSUE), sync rate, MU#", "VERIFIED", ""]
]

with open(cci_csv_path, 'r', encoding='utf-8') as f:
    existing_cci = f.read()

with open(cci_csv_path, 'a', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    for row in si_cci_rows:
        if row[0] not in existing_cci or row[1] not in existing_cci:
            writer.writerow(row)
print("Updated docs/inventory/cci_commands.csv")

# 5. Update docs/inventory/rest_endpoints.csv
rest_csv_path = 'docs/inventory/rest_endpoints.csv'
si_rest_rows = [
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs", "GET", "Query all ShadowImage pairs", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18", "Valid user session token", "Returns list of SI pairs with P-VOL/S-VOL IDs, status, MU#, CTG ID", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs", "POST", "Create ShadowImage pair", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18; ShadowImage User Guide p. 110", "Target LDEVs in SMPL state; matching capacity/emulation", "Creates SI pair; transitions SMPL -> COPY -> PAIR", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs/{localCopyPairId}", "GET", "Get specific ShadowImage pair details", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18", "Pair exists", "Returns detailed sync rate, status, MU#, and CTG ID", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs/{localCopyPairId}", "DELETE", "Delete ShadowImage pair", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18; ShadowImage User Guide p. 110", "Pair in PAIR, PSUS, or PSUE status", "Deletes pair relationship; returns volumes to SMPL", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs/{localCopyPairId}/actions/split/invoke", "POST", "Split ShadowImage pair", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18; ShadowImage User Guide p. 110", "Pair in PAIR status", "Splits pair; transitions to PSUS", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs/{localCopyPairId}/actions/resync/invoke", "POST", "Resynchronize ShadowImage pair", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18; ShadowImage User Guide p. 110", "Pair in PSUS or PSUE status", "Resynchronizes pair; transitions to PAIR", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs/{localCopyPairId}/actions/restore/invoke", "POST", "Restore ShadowImage pair (Reverse Copy)", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18; ShadowImage User Guide p. 110", "Pair in PSUS or PSUE status; P-VOL offline; L1 pair only", "Restores P-VOL from S-VOL; transitions RCPY -> PAIR", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs/{localCopyPairId}/actions/swap/invoke", "POST", "Swap ShadowImage volume roles", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18; ShadowImage User Guide p. 178", "Pair in PSUS or PSUE status; SOM 1 enabled", "Swaps P-VOL and S-VOL roles", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copygroups", "GET", "Query ShadowImage copy groups", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18", "Valid user session token", "Returns list of SI local copy groups", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copygroups", "POST", "Create local copy group", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18", "Valid user session token", "Creates CTG copy group container", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copygroups/{copyGroupName}", "DELETE", "Delete local copy group", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18", "Group exists", "Deletes copy group container", "VERIFIED", ""],
    ["/ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copygroups/{copyGroupName}/actions/split/invoke", "POST", "CTG split across local copy group", "FAMILY-5000", "REST API Reference MK-26VSP1B027-04 p. 18; ShadowImage User Guide p. 110", "All pairs in copy group in PAIR status", "Splits all pairs in group consistently to PSUS", "VERIFIED", ""]
]

with open(rest_csv_path, 'r', encoding='utf-8') as f:
    existing_rest = f.read()

with open(rest_csv_path, 'a', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    for row in si_rest_rows:
        if row[0] not in existing_rest or row[2] not in existing_rest:
            writer.writerow(row)
print("Updated docs/inventory/rest_endpoints.csv")

# 6. Update docs/CAPABILITY_MATRIX.md
cap_path = 'docs/CAPABILITY_MATRIX.md'
with open(cap_path, 'r', encoding='utf-8') as f:
    cap_content = f.read()

old_rep001 = """| REP-001 | ShadowImage (Local Mirror Replication) | Conditional (SI License Required; Provisioning Guide confirms SI for VSP 5000) | CCI 01-89-03 / REST API v1 | ShadowImage | Primary LDEV, Secondary LDEV (Internal/External/DP-VOL), Mirror Unit (MU# 0-2) | `paircreate -g <grp> -d <dev> [-m <MU#>] [-c <pace>] [-split]`, `pairsplit -g <grp> -d <dev> [-m <MU#>] [-fq normal|quick]`, `pairresync -g <grp> -d <dev> [-m <MU#>] [-restore]`, `pairdisplay -g <grp> -d <dev> -fc` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs`, `POST .../local-copypairs`, `GET .../local-copypairs/{localCopyPairId}`, `DELETE .../local-copypairs/{localCopyPairId}`, `POST .../actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/restore/invoke` (Family Verified) | **No** — Basic CCI command syntax and REST endpoints verified. Detailed state machine, reverse resync, quick split/restore, and MU cascading require ShadowImage User Guide. | TBD | CCI Cmd Ref p. 488-545; CCI User Guide p. 11, 41, 126-128; REST API Ref p. 18 |"""

new_rep001 = """| REP-001 | ShadowImage (Local Mirror Replication) | VSP 5000 Family Verified (Includes VSP 5600; SI License Required) | SVOS 9.8.6 / CCI 01-89-03 / REST API v1 | ShadowImage | Primary LDEV, Secondary LDEV (Internal/External/DP-VOL), Mirror Unit (MU# 0-2 for L1, 1-2 for L2) | `paircreate -g <grp> -d <dev> -m grp|dontcare|manual [<MU#>] [-c <pace>] [-split] [-fq normal|quick]`, `pairsplit -g <grp> -d <dev> [-m <MU#>] [-C <pace>] [-fq normal|quick] [-E|-S]`, `pairresync -g <grp> -d <dev> [-m <MU#>] [-c <pace>] [-fq normal|quick] [-restore] [-swaps]`, `pairdisplay -g <grp> -d <dev> [-m <MU#>] -fc` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-copypairs`, `POST .../local-copypairs`, `GET .../local-copypairs/{localCopyPairId}`, `DELETE .../local-copypairs/{localCopyPairId}`, `POST .../actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/restore/invoke`, `POST .../actions/swap/invoke`, `GET/POST/DELETE .../local-copygroups`, `POST .../local-copygroups/{copyGroupName}/actions/split/invoke` (Family Verified) | **Yes** — ShadowImage product behavior, local full-copy architecture, MU numbers (0..2 for L1, 1..2 for L2), 2-layer cascade hierarchy, differential tables (256 KB slot / 20,448 slots/table), pair tables (up to 36 diff tables/pair table), DP-VOL > 4 TB Hierarchy Memory allocation, pair states (`SMPL`, `SMPL(PD)`, `COPY(PD)`/`COPY`, `PAIR`, `COPY(SP)`/`COPY`, `PSUS(SP)`/`PSUS`, `PSUS` [PSUS/SSUS], `COPY(RS)`/`COPY`, `COPY(RS-R)`/`RCPY`, `PSUE`), Quick Split vs Steady Split, Quick Restore vs Reverse Copy, consistency groups (max 128 CTGs, IDs 0..127, 8,192 pairs/CTG), copy multiplexing (SOM 23 max 504 pairs), copy pace (1..15), multi-product volume sharing, CCI CLI commands, REST API endpoints, SIMs (`603000`, `620xxx`, `622xxx`, `62Axxx`), history event codes (4710..47EB), and comprehensive SSB1/SSB2 catalog (`2E31`/`B9A0` + `0C94..0C95`, `200D..20FC`, `22F6..22F9`, `2301..23EF`) verified from `MK-98RD9021-16`. | SIMs `603000`, `620xxx`, `622xxx`, `62Axxx`, LDEV blockade SIMs | Hitachi ShadowImage User Guide MK-98RD9021-16, p. 2-45, 76-112, 178-182; CCI Cmd Ref p. 488-545; REST API Ref p. 18 |"""

if old_rep001 in cap_content:
    cap_content = cap_content.replace(old_rep001, new_rep001)

section_5_5 = """
### 5.5 ShadowImage (Local Mirror Replication) Specification (Verified against MK-98RD9021-16)

#### A. Architectural Rules & Sizing Formulas
| Rule Category | Documented Specification & Behavior | Source Page |
|---|---|---|
| **Local Full-Copy Architecture** | Creates full point-in-time copies of production volumes (P-VOL) to secondary volumes (S-VOL) within the same storage system. Initial copy executes full block copy; subsequent writes in `PAIR` state are mirrored synchronously. Split locks point-in-time image; S-VOL becomes immediately accessible. | p. 2, 77 |
| **Mirror Units & Cascading Hierarchy** | Level 1 (L1) pairs support MU **0, 1, or 2** (max **3 S-VOLs** per P-VOL). Level 2 (L2 / Cascaded) pairs support MU **1 or 2** (max **2 S-VOLs** per node volume). Max cascade depth is **2 layers** (Root $\\rightarrow$ Node $\\rightarrow$ Leaf). Cascading beyond 2 layers is rejected (SSB `2328`). Reverse restore on L2 pairs is prohibited (SSB `2310`). | p. 9, 80-82, 104 |
| **Differential Table Sizing Formula** | $\\text{Differential Tables per Pair} = \\lceil (\\text{Capacity KB} / 256) / 20448 \\rceil$ (where 20,448 is slots managed per differential table; 1 slot = 256 KB = 512 blocks). $\\text{Pair Tables per Pair} = \\lceil \\text{Diff Tables} / 36 \\rceil$ (up to 36 diff tables managed per pair table). | p. 11-13 |
| **DP-VOL > 4 TB Hierarchy Memory Allocation** | For DP-VOLs exceeding **4 TB** ($> 4,194,304\\text{ MB}$), differential tables are placed in **Hierarchy Memory** instead of Shared Memory, consuming zero shared memory differential tables. | p. 12, 116 |
| **System Numerical Limits** | Max **32,768 pairs** per storage system (VSP 5000 Series). Max **128 Consistency Groups** for SI/SIz (CTG IDs `0` to `127` / `0x00` to `0x7F`); max **8,192 pairs** per CTG. Max **504 concurrent background copy jobs** (SOM 23). Storage system history log stores up to **1,024,000 tasks**. | p. 10, 42, 87, 180 |
| **Quick Split vs Steady Split** | **Steady Split (`-fq normal`)**: Differential data is copied to S-VOL until 100% synchronized, then pair splits to `PSUS` (`COPY(SP)` $\\rightarrow$ `PSUS`). **Quick Split (`-fq quick`)**: Pair splits immediately to `PSUS(SP)`; S-VOL becomes immediately read/write accessible; remaining differential data copies in background (`PSUS(SP)` $\\rightarrow$ `PSUS`). | p. 77, 110, 166 |
| **Quick Restore vs Reverse Copy** | **Reverse Copy (`-restore -fq normal`)**: S-VOL differential data copied back to P-VOL while P-VOL is read-only (`COPY(RS-R)`/`RCPY` $\\rightarrow$ `PAIR`). **Quick Restore (`-restore -fq quick`)**: P-VOL immediately becomes accessible; differential data copied from S-VOL in background. P-VOL must not be online to host during command issuance (SSB `231F`). | p. 78, 110, 171 |
| **Multi-Product Interoperability** | SI P-VOL can be shared with TI (MU 0..2 reserved for SI), TC (MU 0..2; Quick Restore requires TC `PSUS`/`PSUE`), UR (Quick Restore requires UR `PSUS`/`PSUE`; UR Journal volumes prohibited), and GAD (Quorum Disk volumes prohibited). | p. 10, 19-41, 107 |

#### B. State Separation Matrix
ShadowImage state architecture separates **HDvM - SN GUI Status**, **CCI CLI Status**, **Host Access Permissions**, and **Copy Processing**:

| HDvM - SN Status | CCI P-VOL Status | CCI S-VOL Status | Operational Meaning | P-VOL Access | S-VOL Access | Source Page |
|---|---|---|---|---|---|---|
| `SMPL` | `SMPL` | `SMPL` | Volume is not part of a pair. | Read/Write | Read/Write | p. 76 |
| `SMPL(PD)` | `SMPL` | `SMPL` | Pair deletion is in progress; tables being deallocated. | Read/Write | Blocked / Prior | p. 76 |
| `COPY(PD)` / `COPY` | `COPY` | `COPY` | Initial copy is in progress (`paircreate`). | Read/Write | Read-Only | p. 77 |
| `PAIR` | `PAIR` | `PAIR` | Pair is synchronized; continuous update copy active. | Read/Write | Read-Only | p. 77 |
| `COPY(SP)` / `COPY` | `COPY` | `COPY` | Steady Split in progress; differential data copying prior to split. | Read/Write | Read-Only | p. 77 |
| `PSUS(SP)` / `PSUS` | `PSUS` | `PSUS` | Quick Split in progress; background copy active; S-VOL immediately R/W. | Read/Write | Read/Write | p. 77 |
| `PSUS` | `PSUS` | `SSUS` | Pair is split; differential tracking active on P-VOL & S-VOL. | Read/Write | Read/Write | p. 77, 78 |
| `COPY(RS)` / `COPY` | `COPY` | `COPY` | Normal resynchronization in progress (P-VOL $\\rightarrow$ S-VOL). | Read/Write | Read-Only | p. 77 |
| `COPY(RS-R)` / `RCPY` | `RCPY` | `RCPY` | Reverse resync / Quick Restore in progress (S-VOL $\\rightarrow$ P-VOL). | Read-Only | Read-Only | p. 78 |
| `PSUE` | `PSUE` | `PSUE` | Pair suspended due to error condition or manual suspension (`-E`). | Read/Write | Read-Only | p. 78 |

#### C. Complete ShadowImage State Transition Matrix (14 Transitions)

| ID | From State | Trigger / Operation | To State | P-VOL Effect | S-VOL Effect | Differential Bitmap Effect | Host I/O Effect (P-VOL / S-VOL) | Failure Condition | Source Page |
|---|---|---|---|---|---|---|---|---|---|
| **TR-SI-01** | `SMPL` | `paircreate` | `COPY(PD)`/`COPY` | Allocates pair & differential tables | Binds S-VOL (MU 0..2) | Marks entire volume differential (100%) | P-VOL: R/W<br>S-VOL: Read-Only | SSB `2309`, `2326`, `2331` | p. 21, 77, 110 |
| **TR-SI-02** | `COPY(PD)` | Initial copy reaches 100% | `PAIR` | Synchronized | Synchronized mirror | Bitmaps cleared | P-VOL: R/W<br>S-VOL: Read-Only | Background failure $\\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-03** | `PAIR` | `pairsplit -fq normal` (Steady Split) | `COPY(SP)`/`COPY` | Flushes pending updates | Copies delta data | Merges update delta | P-VOL: R/W<br>S-VOL: Read-Only | Timeout `EX_EWSTOT` $\\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-04** | `COPY(SP)` | Steady copy completes 100% | `PSUS` | Decouples mirror | Locks point-in-time image | Begins dual tracking (P & S) | P-VOL: R/W<br>S-VOL: Read/Write | Drive failure $\\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-05** | `PAIR` | `pairsplit -fq quick` (Quick Split) | `PSUS(SP)`/`PSUS` | Decouples immediately | S-VOL point-in-time established | Background copy initiated | P-VOL: R/W<br>S-VOL: Read/Write | Background error $\\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-06** | `PSUS(SP)` | Background copy completes 100% | `PSUS` | Continues normal I/O | All pre-split blocks destaged | Retains split delta bitmap | P-VOL: R/W<br>S-VOL: Read/Write | Background error $\\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-07** | `PSUS` | `pairresync -fq normal` (Normal Resync) | `COPY(RS)`/`COPY` | P-VOL delta copied to S-VOL | Overwrites S-VOL delta | Clears S-VOL differential bits | P-VOL: R/W<br>S-VOL: Read-Only | Drive error $\\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-08** | `COPY(RS)` | Normal resync reaches 100% | `PAIR` | Synchronized | Synchronized mirror | Bitmaps cleared | P-VOL: R/W<br>S-VOL: Read-Only | Background error $\\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-09** | `PSUS` | `pairresync -fq quick` (Quick Resync) | `PAIR` | Updates synced immediately | Resyncs via background delta | Background delta applied | P-VOL: R/W<br>S-VOL: Read-Only | Background error $\\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-10** | `PSUS` | `pairresync -restore` (Reverse Copy) | `COPY(RS-R)`/`RCPY` | P-VOL overwritten by S-VOL delta | Serves as restore source | Overwrite bitmap applied | P-VOL: Read-Only<br>S-VOL: Read-Only | L2 pair $\\rightarrow$ SSB `2310` | p. 21, 78, 110 |
| **TR-SI-11** | `COPY(RS-R)` | Reverse copy reaches 100% | `PAIR` | Restored to S-VOL state | Re-synchronized | Differential bitmap cleared | P-VOL: R/W<br>S-VOL: Read-Only | Background error $\\rightarrow$ `PSUE` | p. 21, 78 |
| **TR-SI-12** | `PSUS` | `pairresync -fq quick -restore` (Quick Restore) | `PAIR` | P-VOL swapped with S-VOL delta | Background restore copy active | Background reverse copy | P-VOL: R/W<br>S-VOL: Read-Only | P-VOL online $\\rightarrow$ SSB `231F` | p. 21, 78, 110 |
| **TR-SI-13** | Any State | Hardware / Drive / Track / CTG Failure | `PSUE` | Update copy aborted | Marked unsynchronized | Entire volume marked differential | P-VOL: R/W<br>S-VOL: Read-Only | Emits SIM `620xxx`/`622xxx` | p. 21, 78, 95 |
| **TR-SI-14** | `PAIR`/`PSUS`/`PSUE` | `pairsplit -S` | `SMPL(PD)` $\\rightarrow$ `SMPL` | Releases pair & differential tables | Unbinds S-VOL | Deallocates tables | P-VOL: R/W<br>S-VOL: Read/Write | `PSUS(SP)` active $\\rightarrow$ SSB `23EF` | p. 21, 76, 110 |

#### D. Documented Service Information Messages (SIMs) & Event Codes
- **SIM Codes**: `603000` (Snapshot estimated manageable capacity < 5% shared memory limit), `620xxx` (Storage system warning threshold exceeded), `622xxx` (Pool full / capacity exhausted), `62Axxx` (Pool utilization upper limit reached).
- **History Event Codes**: `4710` (PAIR START), `4720` (PAIR END), `4730` (PSUS START), `4740` (PSUS END), `4750` (COPY(RS)/COPY START or COPY(RS-R)/RCPY START), `4760` (COPY(RS)/COPY END or COPY(RS-R)/RCPY END), `4780` (Unpaired), `4790` (PSUE), `47D0` (COPY ABNORMAL END), `47E9` (INITIALIZE START), `47EA` (INITIALIZE END), `47EB` (INITIALIZE ENDED ABNORMAL).

#### E. Important SSB1 / SSB2 Error Codes Table
*Applicable to SSB1 codes `2E31`, `B9A0`, `B9A1`, `B9A2`, `B9A5`, `B9A6`, `B9AE`, `B9AF`, `B9E1`, `B901` (p. 97-110):*

| SSB1 Code | SSB2 Code | Command | Root Cause & Failure Condition | Source Page |
|---|---|---|---|---|
| `2E31` / `B9A0` | `0C94` / `0C95` | All commands | P-VOL or S-VOL is an unavailable Data Reduction shared volume. | p. 97 |
| `2E31` / `B9A0` | `200D` | `paircreate` | Specified DP-VOL is not associated with a pool, or is a pool volume. | p. 98 |
| `2E31` / `B9A0` | `201B` | `pairsplit` | CTG split rejected because shared UR pair is not in `PAIR`/`PSUS`/`PSUE`. | p. 98 |
| `2E31` / `B9A0` | `2026` | `pairresync -restore` | Quick Restore rejected because cache mode of external volume is inappropriate. | p. 98 |
| `2E31` / `B9A0` | `2036` / `2037` | `paircreate` | GAD quorum disk volume specified as SI P-VOL or S-VOL. | p. 98 |
| `2E31` / `B9A0` | `2047` / `2048` | All commands | Current firmware version does not support command or volume size. | p. 98 |
| `2E31` / `B9A0` | `205B` | `paircreate` | Specified MU number is already in use for the P-VOL. | p. 99 |
| `2E31` / `B9A0` | `2060` / `2061` | All commands | Specified volume is a Universal Replicator journal volume. | p. 99 |
| `2E31` / `B9A0` | `2077` | `pairresync -restore` | Quick Restore rejected because P-VOL is used as an SI S-VOL. | p. 100 |
| `2E31` / `B9A0` | `2089` / `208A` | `pairresync -restore` | Quick Restore rejected because P-VOL or S-VOL is undergoing Quick Format. | p. 100 |
| `2E31` / `B9A0` | `20EC` | `paircreate` | Volume is undergoing online data migration with Cache Through mode. | p. 102 |
| `2E31` / `B9A0` | `20F2` | All commands | Physical serial numbers do not match between VSM instances. | p. 102 |
| `2E31` / `B9A0` | `2301` | All commands | Insufficient installed shared memory or ShadowImage is not installed. | p. 103 |
| `2E31` / `B9A0` | `2306` | `paircreate` | LBA block size differs between P-VOL and S-VOL. | p. 103 |
| `2E31` / `B9A0` | `2309` | `paircreate` | Total storage system SI pair limit exceeded (32,768). | p. 103 |
| `2E31` / `B9A0` | `230A` | `paircreate` | S-VOL is already the P-VOL of an SI pair with MU number 0. | p. 103 |
| `2E31` / `B9A0` | `230B` | All commands | Pair task rejected because pair is currently being suspended or deleted. | p. 103 |
| `2E31` / `B9A0` | `2310` | All commands | CTG ID conflict (L1 vs L2), P-VOL in Quick Split, Quick Restore on L2 pair, or CTG pair in invalid status. | p. 103, 104 |
| `2E31` / `B9A0` | `2312` | `paircreate` | Volume specified as S-VOL is online to host. | p. 104 |
| `2E31` / `B9A0` | `2314` | `paircreate` | Volume specified as S-VOL is already S-VOL of another split pair. | p. 104 |
| `2E31` / `B9A0` | `231F` | `pairresync -restore` | Quick Restore rejected because P-VOL is online to host. | p. 104 |
| `2E31` / `B9A0` | `2324` / `2325` | `paircreate` | Number of slots of P-VOL or S-VOL exceeds upper limit. | p. 104 |
| `2E31` / `B9A0` | `2326` | `paircreate` | P-VOL already has maximum allowed S-VOLs (3 S-VOLs at L1). | p. 104 |
| `2E31` / `B9A0` | `2327` | `paircreate` | Node volume already has maximum allowed S-VOLs (2 S-VOLs at L2). | p. 104 |
| `2E31` / `B9A0` | `2328` | `paircreate` | Pair configuration exceeds maximum cascade depth (2 layers). | p. 104 |
| `2E31` / `B9A0` | `2329` | `paircreate` | Volume specified as S-VOL is already S-VOL of an existing pair. | p. 104 |
| `2E31` / `B9A0` | `232A` | `paircreate` | Pair creation would exceed licensed ShadowImage capacity. | p. 104 |
| `2E31` / `B9A0` | `2331` | `paircreate` | Capacity of P-VOL does not match capacity of S-VOL. | p. 105 |
| `2E31` / `B9A0` | `2336` | `paircreate` | Emulation type of P-VOL does not match emulation type of S-VOL. | p. 105 |
| `2E31` / `B9A0` | `233B` | `paircreate` | Volume specified as S-VOL is a root volume. | p. 105 |
| `2E31` / `B9A0` | `233D` | `pairsplit` | L2 pair split rejected because parent L1 pair is not in `PSUS` status. | p. 105 |
| `2E31` / `B9A0` | `2398` | `pairresync -restore` | Reverse resync rejected because pair is not in `PSUS` or `PSUE` status. | p. 108 |
| `2E31` / `B9A0` | `23EF` | `pairsplit -S` | Pair deletion rejected because P-VOL and S-VOL are undergoing Quick Split (`PSUS(SP)`). | p. 109 |
"""

if "### 5.5 ShadowImage" not in cap_content:
    insert_target = "## 6. Security, User Roles & Audit Logging"
    if insert_target in cap_content:
        cap_content = cap_content.replace(insert_target, section_5_5 + "\n---\n\n" + insert_target)
    else:
        cap_content += "\n" + section_5_5

with open(cap_path, 'w', encoding='utf-8') as f:
    f.write(cap_content)
print("Updated docs/CAPABILITY_MATRIX.md with Section 5.5")
print("All documentation files updated successfully for Stage 9!")
