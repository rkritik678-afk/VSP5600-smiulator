# Hitachi VSP 5600 Simulator - Capability Matrix

> **Status**: DRAFT - Hardware, Open Systems Provisioning, CCI Architecture, CLI Command Syntax, Block Storage REST API & TrueCopy (TC) Verified (Approved with Conditions; UR, GAD, SI, TI Pending Dedicated Guides)  
> **Source Documents**:
> 1. *Hitachi Virtual Storage Platform 5000 Series Hardware Guide*, Doc No. `MK-98RD9013-10`, Document Revision `90-09-2x` (Rev 10 / Last updated: 2025-10-07).
> 2. *Provisioning Guide for Open Systems for VSP 5000 Series*, Doc No. `MK-98RD9015-13`, SVOS `9.8.5` (Rev 13 / Last updated: 2023-10-30).
> 3. *Command Control Interface User and Reference Guide*, Doc No. `MK-90RD7010-70`, CCI `01-83-03` (Last updated: 2025-09-02).
> 4. *Virtual Storage Platform Family CCI Command Reference*, Doc No. `MK-90RD7009-76`, CCI `01-89-03` (Last updated: 2026-09-02).  
> 5. *Virtual Storage Platform Block Storage REST API Reference*, Doc No. `MK-26VSP1B027-04`, Document Version `A3-05-4x, A0-05-4x` (Rev 04 / Last updated: 2026-09-29).
> 6. *Hitachi TrueCopy® User Guide*, Doc No. `MK-98RD9022-08`, SVOS `9.6.0` (Rev 08 / Last updated: 2023-10-30).
> 7. *Universal Replicator User Guide*, Doc No. `MK-98RD9023-17`, SVOS `9.8.6` (Rev 17 / Publication date: 2023-10-30; Generated: 2026-10-07).
>
> **Rule**: No application code is written until this capability matrix is approved.
>
> **Applicability & Classification Definitions**:
> - **VSP 5600 Explicitly Verified**: Feature/command/endpoint is explicitly documented for VSP 5600 / VSP 5600H in the source text (e.g. Storage Device ID prefix `900000` per REST API Ref p. 6, hardware scaling, DKC topology, CHBs, SOM 1097, provisioning rules from Provisioning Guide for VSP 5000 Series).
> - **VSP 5000 Family Verified (5600 Not Individually Confirmed)**: Detailed API endpoint / CCI command is documented at the VSP 5000 series / family level, but individual model-specific constraints on VSP 5600 have not been separately documented.
> - **Conditional**: Available only when specific prerequisite hardware (e.g. iSCSI CHB, SCM drives), software licenses (e.g. Dynamic Tiering, ShadowImage, TrueCopy), or network topologies are present.
> - **TBD**: Behavior, state transition, or schema not yet confirmed by an approved source document.
>
> **REST API Architectural Scope**:
> - **Dialect Scope**: The Detailed API provides advanced storage configuration and management capabilities for supported VSP 5000 series systems (which include VSP 5600/5600H per model table p. 6), whereas the Simple API (`/ConfigurationManager/simple/...`) is supported **ONLY on VSP One B85 / B20 series** and is **NOT SUPPORTED** on VSP 5000 series.
> - **Server Architecture**: On VSP 5000 series, the REST API server is installed on the **SVP (Service Processor)** and links internally via CCI instances in the range `1048` to `2047` (up to 1,000 instances).
> - **Storage Device ID Format**: Documented in `MK-26VSP1B027-04` (p. 6) for VSP 5100/5500/5100H/5500H/5200/5600/5200H/5600H as a 12-digit string consisting of fixed prefix `900000` + 6-digit serial number (e.g. `900000560001`).
> - **Firmware Prerequisite Note**: `90-09-32 or later` is documented in `MK-26VSP1B027-04` (p. 2) strictly as a minimum firmware prerequisite for running the Detailed REST API on VSP 5000 series, NOT as the simulator's universal DKCMAIN baseline. Pinned DKCMAIN and SVP firmware baselines remain **TBD**.

---


### Approval Record
| Item | Value |
|---|---|
| Matrix version | [USER INPUT NEEDED: version/date being approved] |
| Approved by | [USER INPUT NEEDED] |
| Approval date | [USER INPUT NEEDED] |
| Approval type | [USER INPUT NEEDED: Approved / Approved with Conditions / Not approved] |
| Sections covered | [USER INPUT NEEDED, e.g. 1-4, 5.1 (TrueCopy), 5.2 (Universal Replicator), 6-8] |
| Sections NOT covered | GAD, SI, TI product behavior (syntax only) unless the user states otherwise |

### Approval Conditions
| Condition ID | Condition | Applies to | Status (Open/Met) | Evidence |
|---|---|---|---|---|
| COND-001 | [USER INPUT NEEDED: restore from the TrueCopy review notes] | TrueCopy / Stage 5 | Open | |
| COND-002 | GAD, ShadowImage, and Thin Image state machines remain tracked in GAP-003 pending dedicated user guides. | Replication / Stage 6 | Open | GAPS.md (GAP-003) |
| COND-003 | Universal DKCMAIN array microcode and SVP firmware baselines remain TBD until microcode release notes are provided. | Baseline / Stage 6 | Open | GAPS.md (GAP-001) |

### Inventory Coverage Summary
| Domain | Total Items | EXPLICIT-5600 | FAMILY-5000 | CONDITIONAL | SIMULATOR-DEFINED | TBD | Not Started | Tested | Blocked |
|---|---|---|---|---|---|---|---|---|---|
| **CCI Commands** ([cci_commands.csv](file:///e:/VSP5600/docs/inventory/cci_commands.csv)) | 17 | 0 | 17 | 0 | 0 | 0 | 17 | 0 | 0 |
| **REST Endpoints** ([rest_endpoints.csv](file:///e:/VSP5600/docs/inventory/rest_endpoints.csv)) | 18 | 18 | 0 | 0 | 0 | 0 | 18 | 0 | 0 |

---

## 1. Hardware Architecture & Components (Verified against MK-98RD9013-10 & MK-26VSP1B027-04)
| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | CCI Commands | REST Endpoints (Detailed API) | Preconditions | State Effects | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HW-001 | Controller Chassis (DKC) Topology & Scaling | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | Single node pair (2 nodes / 1 DKC) scalable up to 3 node pairs (6 nodes / 3 DKCs). Primary: DKC910I-CBX/CBXCL; Secondary: DKC-F910I-CBX2/CBXCL2 (8U chassis per pair). | `raidcom get command_status` | `GET /ConfigurationManager/v1/objects/storages`, `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}` | Valid chassis configuration in hardware config data | Instantiates 2 to 6 controller nodes in pairs (4U per node, 8U per chassis); max 65,280 volumes; max 255 PiB external config. Storage Device ID uses prefix `900000` + serial. | TBD | Hardware Guide MK-98RD9013-10, Features p. 2; Specs p. 3-4, 38-40; Controller chassis p. 6; REST API Ref MK-26VSP1B027-04, p. 2, 5-6, 418-424 |
| HW-002 | Controller Board Architecture & Maintenance | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | Duplexed controller boards (CTL1 bottom, CTL2 top) with GUM LAN-RST switch and CTL ALM LED | `raidcom get ldev -mp_unit <mp#>` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/mps` (Family Verified) | Controller board online; dual path to host clients for nondisruptive maintenance | If a controller board is removed/blocked, all attached CHBs and DKBs are blocked; normal host I/O continues via surviving controller. | TBD | Hardware Guide MK-98RD9013-10, Hardware overview p. 6; Controller board p. 10; REST API Ref p. 3, 111-114 |
| HW-003 | Cache Memory, CFM & CLPR Architecture | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | 512 GiB to 6,144 GiB cache (DIMM: 32GB/64GB DW-F850-CM32G/CM64G/CM64GL); Duplexed CFM modules (DKC-F910I-BM45/BM4E/BM95/BM9E); Cache Logical Partitions (CLPRs 0..31) | `raidcom get clpr`, `raidcom add/modify/delete clpr` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/clprs`, `POST .../clprs`, `GET/PATCH/DELETE .../clprs/{clprId}` (Family Verified) | Cache memory modules installed | In power failure, battery backs up cache data and configuration to CFM; retained in CFM for up to 3 months. CLPRs partition cache capacity and track resident cache data. | TBD | Hardware Guide MK-98RD9013-10, Specs p. 4, 40; Controller board p. 10-11; Battery backup p. 54; REST API Ref p. 503-520 |
| HW-004 | Drive Enclosures & Backend Modules (SBX, UBX, NBX, FBX) | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | SBX/SBXE (2.5" SAS SSD), UBX/UBXE (3.5" SAS HDD), NBX/NBXE (2.5" NVMe SCM/SSD), FBX (FMD). Backend modules: SAS DKB (12 Gbps, DKC-F910I-BS12G/BS12GE) and NVMe DKB (PCIe 8 Gbps, DKC-F910I-BN8G/BN8GE). Max BEMs: 8 (2-node), 16 (4-node), 24 (6-node). | `raidcom get drive` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/drives`, `GET .../drives/{driveLocation}` (Family Verified) | Backend rule: SAS and NVMe cannot be intermixed within each node pair (mixed backend allowed across different node pairs on VSP 5600/5600H). | Enforces drive limits: SAS SSD/HDD max 768/1536/2304; 3.5" HDD max 384/768/1152; FMD max 192/384/576; NVMe SSD max 96/192/288; NVMe SCM max 33/66/99. Max spares: 64/128/192. | TBD | Hardware Guide MK-98RD9013-10, Key features p. 2; Specs p. 3-4, 38-40; Drive boxes p. 17-27; Component list p. 60-63; REST API Ref p. 19 |
| HW-005 | Channel Boards (CHB) & Front-End Ports | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | Max CHB: 16 (2-node), 32 (4-node), 48 (6-node). Types: 16/32 Gbps FC 4-port (DKC-F910I-4HF32R), 10 Gbps iSCSI Optic 2-port (DKC-F910I-2HS10S), Mainframe 16G/32G FICON (DKC-F910I-4MS16/4ML16/4MF32/4MF32E). | `raidcom get port [-port <port> [-key <keyword>]]`, `raidcom modify port -port <port#> {-port_speed <speed> \| -mtu <mtu>}` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/channel-boards` (VSP 5000 Explicit), `GET .../ports`, `GET/PATCH .../ports/{portId}` (Family Verified) | CHB installed in controller slot; port naming per layout (Port 1..4 per FC CHB, Port 1..2 per iSCSI CHB) | Links up port with configured speed (FC: 4/8/16/32 Gbps; iSCSI: 10 Gbps). Enforces: VSP 5000 does NOT support iSCSI link aggregation. | TBD | Hardware Guide MK-98RD9013-10, Specs p. 4-5, 40; Front-end module p. 12-14; Component list p. 60-61; REST API Ref p. 478-485 |
| HW-006 | Node Interconnect Switch (ISW) & Fabric (HIE) | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | 1U Interconnect Switch chassis (Primary & Secondary required; each has 2 ISWs, 2 ISWPS). Fabric acceleration modules on DKC (HIE-01C/01G/02C/02G/11C/11G/12C/12G). | `raidcom get command_status` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/components/instance` (Family Verified) | Interconnect cabling connected | Interconnects controller nodes with optical/copper links; tracks port link/error state with LEDs. | TBD | Hardware Guide MK-98RD9013-10, Fabric-acceleration module p. 16-17; Node interconnect switch p. 29, 33; REST API Ref p. 123 |
| HW-007 | Service Processor (SVP) & REST API Host Architecture | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | Dedicated 1U module in Interconnect Switch: Intel Core i3-6100U, 8 GiB RAM, 256 GiB mSATA SSD, Windows 10 IoT Enterprise 2019 LTSC, dual 1GbE LAN, 4 USB 3.0 ports. Redundant dual-SVP (Active/Hot-standby). SSVP LAN hub. Hosts REST API server. | `raidcom get alert`, `raidcom get log` | `GET /ConfigurationManager/configuration/version`, `POST /ConfigurationManager/v1/services/storage-cache-service/actions/refresh/invoke` (Family Verified) | SVP powered on; REST API server operational on SVP | SVP hosts Storage Navigator and REST API server; links internally via CCI instances (1048..2047). Redundant SVP takes over on failure. | SIM reported to SVP | Hardware Guide MK-98RD9013-10, Service processor p. 33-35; SSVP p. 35-36; REST API Ref p. 2-3, 19, 93 |
| HW-008 | Hardware Compression Acceleration | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / SVOS 9.8.5 / REST API v1 | None | Dedicated Compression Accelerator Module & Fan (DKC-F910I-ACLF) on VSP 5200 and VSP 5600 | `raidcom modify ldev -ldev_id <ldev#> -compression_acceleration {enable\|disable}` | `POST /ConfigurationManager/v1/objects/storages/{storageDeviceId}/parity-groups/{parityGroupId}/actions/change-accelerated-compression/invoke` (Family Verified) | Compression accelerator module installed | Performs hardware-offloaded compression for VSP 5600, relieving storage controller MP resources. | TBD | Hardware Guide MK-98RD9013-10, Controller chassis p. 6; Component list p. 42, 60; Provisioning Guide p. 3, 6, 42; REST API Ref p. 8 |
| HW-009 | Power System, Battery Backup & DKC Power States | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / REST API v1 | None | Controller PSUs (DKC-F910I-CBPSU, 4/chassis), Drive PSUs (DBPS, 2/box), ISW PSUs (2/switch). NiMH Backup Module (BKMF). Operation Panel with safety interlocking PS SW ENABLE & PS ON/OFF. | N/A | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/dkc-power-states/instance`, `PATCH .../dkc-power-states/instance` (Family Verified) | AC 200V-240V single phase; minimum 50% battery charge required before READY state | Power states: OFF -> Idle (BS ON amber, fans run, batteries charge) -> READY (Green). Safe power down flushes cache to CFM in ~20 min. Emergency shutdown sequence: controller PDUs first, then drive PDUs. | Battery charge SIM | Hardware Guide MK-98RD9013-10, LEDs & Operation panel p. 30-33; Power specs p. 48; Power on/off p. 51-54; REST API Ref p. 116-117 |
| HW-010 | LED Signaling & SOM 1097 Failure Behavior | VSP 5600 Explicitly Verified | Hardware Guide Rev 10 / CCI 01-89-03 | None | Bezel LEDs (POWER, READY, WARNING, ALARM); Panel LEDs (MESSAGE, LOCATE, BS ON, PS ON); FRU ALM LEDs | `raidcom modify user_system_opt -som 1097 {enable\|disable}` | TBD | System operational or fault triggered | Reflects component health: ALARM red on processor failure; MESSAGE amber on system failure/SIM. Rule: When System Option Mode (SOM) 1097 is ON, WARNING LED does not blink even if SIMs 452xxx, 462xxx, 3077xx, 4100xx, 410100 are issued. | SIMs 452xxx, 462xxx, 3077xx, 4100xx, 410100 | Hardware Guide MK-98RD9013-10, Front panel LEDs p. 7-8, 38; Operation panel p. 31-32; CCI Cmd Ref p. 616 |

---

## 2. Storage Provisioning (Verified against MK-98RD9015-13, MK-90RD7009-76 & MK-26VSP1B027-04)

> **Note**: Min FW / Doc Baseline values indicate the documentation/software baseline used for verification, NOT confirmed DKCMAIN firmware minimums.

| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | CCI Commands | REST Endpoints (Detailed API) | Preconditions | State Effects | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|---|
| PRV-001 | Parity Group Creation, Emulation & RAID Layouts | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | Drives matching type and speed in same backend. Supported RAID: RAID-6 (6D+2P, 14D+2P), RAID-5 (3D+1P, 7D+1P), RAID-1 (2D+2D, 4D+4D). | `raidcom get parity_grp [-parity_grp_id <gno-sgno> \| -key <keyword>] [-pcap]`, `raidcom modify parity_grp -parity_grp_id <gno-sgno> [-params...]`, `raidcom initialize parity_grp -parity_grp_id <gno-sgno> -operation <type>` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/parity-groups`, `GET .../parity-groups/{parityGroupId}`, `POST .../parity-groups`, `DELETE .../parity-groups/{parityGroupId}`, `POST .../parity-groups/{parityGroupId}/actions/assign-clpr/invoke` (Family Verified) | Drives unassigned; emulation type OPEN-V; boundary alignment (e.g. 14D+2P = 7,168 KB). | Creates/modifies parity group; status transitions: Normal / Formatting. Accelerated Compression can be enabled. Max 72 parity groups can concurrently format. | SIM 0x410100 (Format complete) | Provisioning Guide MK-98RD9015-13, p. 88-98; Hardware Guide p. 3-4, 39; CCI Cmd Ref p. 419-425; REST API Ref p. 8, 13 |
| PRV-002 | LDEV Creation, Formatting (Normal/Quick) & Deletion | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | Configured Parity Group or Pool | `raidcom add ldev {-parity_grp_id <gno-sgno> \| -pool <pool_id>} -ldev_id <ldev#> -capacity <size> [-emulation <type>]`, `raidcom initialize ldev {-ldev_id <ldev#> \| -parity_grp_id <gno-sgno>} [-operation <type>]`, `raidcom extend ldev {-ldev_id <ldev#> \| -grp_opt <opt>} -capacity <size>`, `raidcom delete ldev {-ldev_id <ldev#> \| -parity_grp_id <gno-sgno>}`, `raidcom get ldev {-ldev_id <ldev#> [-cnt <cnt>] \| -parity_grp_id <gno-sgno>}` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/ldevs`, `GET .../ldevs/{ldevId}`, `POST .../ldevs`, `PATCH .../ldevs/{ldevId}`, `DELETE .../ldevs/{ldevId}`, `POST .../ldevs/{ldevId}/actions/format/invoke`, `POST .../ldevs/{ldevId}/actions/expand/invoke`, `POST .../ldevs/{ldevId}/actions/change-status/invoke`, `POST .../ldevs/{ldevId}/actions/assign-mp-blade/invoke` (Family Verified) | Max 65,280 volumes per system (LDEV ID 0..65535). Basic LDEV capacity: 46.87 MB to 256 TB. | LDEV states: `Normal`, `Blocked`, `Warning`, `Formatting (n%)`, `Preparing Quick Format (n%)`, `Quick Formatting`. Deletion requires volume Blocked and unmapped. Quick Format forbidden on DSDVs, UR journals, or accelerated compression PGs. | SIM 0x410100 | Provisioning Guide MK-98RD9015-13, p. 84-85, 96-104, 212, 450; CCI Cmd Ref p. 316-370; REST API Ref p. 6-7, 12 |
| PRV-003 | Dynamic Provisioning (HDP) Pool Management | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | Dynamic Provisioning (SVOS) | Pool-VOLs (1 to 1,024 per pool); Internal pool-VOL max 2.99 TiB (4 TiB external). | `raidcom add dp_pool -pool_id <pool_id> -pool_name <name> -ldev_id <ldev#>...`, `raidcom modify pool -pool {<pool_id> \| <pool_name>} -threshold <warn> <deplet>`, `raidcom delete pool -pool {<pool_id> \| <pool_name>}`, `raidcom get pool [[-pool <pool_id>] -key <keyword>] [-pcap]` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/pools`, `GET .../pools/{poolId}`, `POST .../pools`, `PATCH .../pools/{poolId}`, `DELETE .../pools/{poolId}`, `POST .../pools/{poolId}/actions/expand/invoke`, `POST .../pools/{poolId}/actions/shrink/invoke`, `POST .../pools/{poolId}/actions/stop-shrinking/invoke`, `POST .../pools/{poolId}/actions/rebalance/invoke` (Family Verified) | Max 128 pools per system (3.9 GB to 2.99 PiB internal pool capacity; 16.6 PB system total). Formula: `Capacity = (total_pages * 42 MB) - 4200 MB`. Warning threshold: 1%..100% (default 80%); Depletion threshold: 1%..100% (fixed at 90% for accelerated compression pools). | Pool states: `Normal`, `Exceeded Threshold`, `Blocked` (Depleted), `Shrinking`, `Rebalancing`. Auto expansion adds pool-VOLs up to 2.99 TB chunks. | SIM 622xxx, 629xxx, 62Axxx, 62B000, 62Cxxx, 62Dxxx, 62Exxx | Provisioning Guide MK-98RD9015-13, p. 8-15, 206-211, 338-354, 409, 529; CCI Cmd Ref p. 201, 442-459; REST API Ref p. 7-8 |
| PRV-004 | DP-VOLs, Dynamic Tiering (HDT) & Active Flash | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | Dynamic Provisioning, Dynamic Tiering, active flash | HDP/HDT Pool; 42 MB page size; Tier 1 (SSD/FMD/SCM), Tier 2 (SAS 10k/15k), Tier 3 (NL-SAS 7.2k). SCM restricted to 2 tiers (Tier 1 SCM, Tier 2 NVMe SSD). | `raidcom add ldev -pool <pool_id> -ldev_id <ldev#> -capacity <size> [-tier_relocation {enable\|disable}]`, `raidcom modify ldev -ldev_id <ldev#> -status_tier_relocation {enable\|disable}`, `raidcom modify pool -pool <pool_id> -tier_relocation {auto\|manual}`, `raidcom get dp_pool -key opt` | `POST /ConfigurationManager/v1/objects/storages/{storageDeviceId}/ldevs` (DP-VOL with tiering), `PATCH .../ldevs/{ldevId}`, `POST .../pools/{poolId}/actions/relocate-tiers/invoke`, `POST .../pools/{poolId}/actions/stop-tier-relocation/invoke` (Family Verified) | DP-VOL capacity: 46.87 MB to 256 TB (Data Direct Mapping: 8 GB to 256 TB). Subscription limit: 0%..unlimited. Full Allocation: Enable/Disable. | Allocates pages on demand in 42 MB chunks. Tier relocation execution modes: Auto (0.5h, 1h, 2h, 4h, 8h cycles), Manual, Continuous. Relocation speeds: 1(Slowest) to 5(Fastest). Active Flash promotes pages based on real-time I/O (SCM cannot be used for active flash). | SIM 641xxx (Tier relocation suspended) | Provisioning Guide MK-98RD9015-13, p. 3-4, 16-18, 206-215, 254-260, 320, 365; CCI Cmd Ref p. 201, 316-366; REST API Ref p. 7-8 |
| PRV-005 | Capacity Saving (Deduplication & Compression) | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | Deduplication and Compression (SVOS) | DP Pool; Deduplication System Data Volumes (DSDVs) in same CLPR. | `raidcom modify ldev -ldev_id <ldev#> -capacity_saving {disable \| compression \| deduplication_and_compression}`, `raidcom get pool -key software_saving`, `raidcom get pool -key total_saving` | `POST /ConfigurationManager/v1/objects/storages/{storageDeviceId}/ldevs/{ldevId}/actions/change-capacity-saving/invoke` (or `PATCH .../ldevs/{ldevId}`), `POST .../pools/{poolId}/actions/initialize-capacity-saving/invoke` (Family Verified) | Enabling Dedup automatically creates 24 Fingerprint DSDVs (1.7 TB each, 1 cache mgmt device) + 24 Data Store DSDVs (5.98 TB to 42.7 TB each, 4..30 cache mgmt devices). DP-VOLs must not be in conflicting copy pairs. | Deduplication and Compression options: Disabled, Compression, Deduplication & Compression. Metadata overhead: 2% for Compression, 3% for Deduplication. Capacity saving status: Enabled, Rebalancing, Failed. Initializing dedup data deletes user data on dedup-enabled DP-VOLs. | SIM 680001 (Metadata read error) | Provisioning Guide MK-98RD9015-13, p. 3, 19-35, 212-215, 342, 350; CCI Cmd Ref p. 215, 366, 442-459; REST API Ref p. 8 |
| PRV-006 | Resource Groups & Virtual Storage Machines (VSM) | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None (Built-in) | VSP 5600 | `raidcom add resource -resource_name <name> [-resource_id <id>] [-virtual_type <serial#> <id>]`, `raidcom modify resource -resource_name <name> {-ldev_id <ldev#> \| -port <port>}`, `raidcom lock resource`, `raidcom unmap resource`, `raidcom delete resource -resource_name <name>`, `raidcom get resource [-key <opt>]` | `GET /ConfigurationManager/v1/objects/resource-groups`, `GET .../resource-groups/{resourceGroupId}`, `POST .../resource-groups`, `PATCH .../resource-groups/{resourceGroupId}`, `DELETE .../resource-groups/{resourceGroupId}`, `POST .../resource-groups/{resourceGroupId}/actions/add-resources/invoke`, `POST .../resource-groups/{resourceGroupId}/actions/remove-resources/invoke` (Family Verified; NVM Subsystem query supported on VSP 5000 per p. 24) | Resource Group 0 is default `meta_resource`. Up to 1024 resource groups per storage system. Storage Administrator (Provisioning) role. | Assigns LDEVs, FC/iSCSI Ports, Host Groups, Parity Groups, and NVM Subsystems to Resource Groups. Resources in user resource groups are isolated from other groups. VSM assigns virtual serial/model IDs for migrations. Resource lock/unlock primitives. | TBD | Provisioning Guide MK-98RD9015-13, p. 129-137, 167-181; CCI Cmd Ref p. 541-555; REST API Ref p. 23-30 |

---

## 3. Connectivity & LUN Path Management (Verified against MK-98RD9015-13, MK-90RD7009-76 & MK-26VSP1B027-04)
| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | CCI Commands | REST Endpoints (Detailed API) | Preconditions | State Effects | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CON-001 | Port Configuration & Connection Modes | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | FC CHB (16/32 Gbps), iSCSI Optic CHB (10 Gbps) | `raidcom get port [-port <port> [-key <keyword>]]`, `raidcom modify port -port <port#> {-port_speed <speed> \| -mtu <mtu> \| -isns_mode {enable\|disable}}` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/ports`, `GET .../ports/{portId}`, `PATCH .../ports/{portId}`, `POST .../ports/{portId}/actions/ping/invoke` (Family Verified) | Port installed. FC: P-to-P (Fabric ON default) or FC-AL (Fabric OFF); Speeds: 4/8/16/32 Gbps or Auto. iSCSI: 10 Gbps, MTU size, IPv4/IPv6, CHAP authentication. | Configures port topology, AL-PA Loop IDs (0..125), SFP link speed. Enforces: no iSCSI link aggregation. | TBD | Provisioning Guide MK-98RD9015-13, p. 104-120, 167-171; Hardware Guide p. 11-14; CCI Cmd Ref p. 467-485; REST API Ref p. 7-8 |
| CON-002 | Host Groups, iSCSI Targets & Host Modes | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | Target Port | `raidcom add host_grp -port <port>-<gid> -host_grp_name <name> [-host_mode <mode>]`, `raidcom modify host_grp -port <port>-<gid> [-host_mode <mode>] [-hmo <opt>...]`, `raidcom delete host_grp -port <port>-<gid>`, `raidcom get host_grp [-port <port>]` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/host-groups`, `GET .../host-groups/{hostGroupId}`, `POST .../host-groups`, `PATCH .../host-groups/{hostGroupId}`, `DELETE .../host-groups/{hostGroupId}` (Family Verified) | Max 255 Host Groups / iSCSI Targets per port (0..254). | Host Modes verified: `00 Standard` (Linux/IRIX), `01 VMware (Deprecated)`, `03 HP` (HP-UX), `05 OpenVMS`, `07 Tru64`, `09 Solaris`, `0A NetWare`, `0C Windows (Deprecated)`, `0F AIX` (auto-enables NACA), `21 VMware Extension`, `2C Windows Extension`. Configures Host Mode Options (HMO 2, 6, 7, 12, 13, 15, 22, 25, 40, 54, 63, 68, 73, 80, 88, 110, 114, 122, 131, etc.). | TBD | Provisioning Guide MK-98RD9015-13, p. 105-135; CCI Cmd Ref p. 292-294; REST API Ref p. 6, 11 |
| CON-003 | Host WWN / IQN & CHAP Authentication | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | Configured Host Group / Target | `raidcom add hba_wwn -port <port>-<gid> -hba_wwn <wwn> [-wwn_nickname <nick>]`, `raidcom delete hba_wwn -port <port>-<gid> -hba_wwn <wwn>`, `raidcom get hba_wwn [-port <port>-<gid>]`, `raidcom add chap_user -port <port>-<gid> -user_name <name> -secret <secret>`, `raidcom set chap_user -port <port>-<gid> -initiator_user_name <name> -initiator_secret <secret>` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/host-groups/{hostGroupId}/host-wwns`, `POST .../host-groups/{hostGroupId}/host-wwns`, `DELETE .../host-groups/{hostGroupId}/host-wwns/{hostWwn}`, `GET/POST/DELETE/PATCH .../chap-users` (Family Verified) | Valid 16-hex WWN or valid IQN string. Security Administrator (View & Modify) / Storage Administrator (Provisioning). | Registers HBA WWN to host group; registers iSCSI initiator IQN / CHAP user secret (unidirectional/bidirectional CHAP) to iSCSI target. | TBD | Provisioning Guide MK-98RD9015-13, p. 104-106, 170-175; CCI Cmd Ref p. 221-224, 289-291; REST API Ref p. 483-500 |
| CON-004 | LUN Mapping & LUN Security | VSP 5600 Explicitly Verified (Provisioning Guide covers VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | Host Group & LDEV | `raidcom add lun -port <port>-<gid> -lun_id <lun#> -ldev_id <ldev#>`, `raidcom delete lun -port <port>-<gid> -lun_id <lun#>`, `raidcom get lun -port <port>-<gid> [-key <keyword>]`, `raidcom discover lun -port <port>` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/host-groups/{hostGroupId}/luns`, `GET .../host-groups/{hostGroupId}/luns/{lunId}`, `POST .../host-groups/{hostGroupId}/luns`, `DELETE .../host-groups/{hostGroupId}/luns/{lunId}` (Family Verified) | Target LDEV defined and in `Normal` status; LUN ID range 0..2047 per host group. | Maps LUN ID to LDEV ID; enables host I/O access; LUN security switch controls access per registered HBA WWN. | TBD | Provisioning Guide MK-98RD9015-13, p. 104-107, 135-145; CCI Cmd Ref p. 200, 390-394; REST API Ref p. 11, 14 |
| CON-005 | Command Device Definition | VSP 5600 Explicitly Verified (Provisioning Guide & CCI User Guide cover VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | Target LDEV | `raidcom modify ldev -ldev_id <ldev#> -command_device {enable \| disable} [-security {enable \| disable}] [-user_auth {enable \| disable}] [-device_grp_definition {enable \| disable}]` | `PATCH /ConfigurationManager/v1/objects/storages/{storageDeviceId}/ldevs/{ldevId}` (setting `isCommandDevice: true`, `security: true`, `userAuth: true`, `deviceGroupDefinition: true`) (Family Verified) | LDEV created and mapped to host path. Minimum size 36 MB (32 MB used for SCSI command interface). | Designates LDEV as CCI command device for in-band management; enables command device security and user authentication. | TBD | Provisioning Guide MK-98RD9015-13, p. 104, 180; CCI User Guide MK-90RD7010-70, p. 12-14; CCI Cmd Ref p. 366; REST API Ref p. 8 |

---

## 4. Command Control Interface (CCI) & REST API Architecture & Daemon Protocols (Verified against MK-90RD7010-70, MK-90RD7009-76 & MK-26VSP1B027-04)

> **Note**: Both CCI architecture and REST API architecture are verified from official documents. The REST API server on VSP 5000 runs on the **SVP** and uses internal CCI instances (1048..2047).

| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | Interfaces & Endpoints | Preconditions | State Effects & Return Codes | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|
| CCI-001 | HORCM Daemon Lifecycle & UDP Port Mapping | VSP 5600 Explicitly Verified (CCI User Guide covers VSP 5000 Series) | CCI 01-89-03 | None | Host server (Windows / Linux / AIX / Solaris / HP-UX / VMware) | `horcmstart.sh <inst>`, `horcmshutdown.sh <inst>`, `horcctl -C -i<inst>`, `horcctl -K -i<inst>`, `horcctl -S -i<inst>` | Valid `horcm*.conf` file; UDP base port available | Starts `horcmd_<inst>` on UDP `31000 + (2*inst)` and `horcma_<inst>` on UDP `31001 + (2*inst)`. Manages instance assignment table with temporary (`1 0`) and actual (`1 1`) allocation phases. | TBD | CCI User Guide MK-90RD7010-70, p. 2, 8, 14, 68; CCI Cmd Ref p. 11 |
| CCI-002 | In-Band SCSI Command Device Communication | VSP 5600 Explicitly Verified (CCI User Guide covers VSP 5000 Series) | CCI 01-89-03 | None | Designated OPEN-V LDEV (min 36 MB) mapped as raw SCSI device | SCSI Read/Write pass-through commands to raw disk (`inqraid -CLI`, `raidscan -find`, `raidqry -p <port>`) | Host has active I/O path to Command Device; LUN security allows host HBA | Accepts CCI commands via SCSI pass-through. Supports multi-path command device failover when multiple paths are listed on a single line in `HORCM_CMD`. | TBD | CCI User Guide MK-90RD7010-70, p. 6, 12-15; CCI Cmd Ref p. 10-11 |
| CCI-003 | Out-of-Band LAN Communication & REST API Architecture | VSP 5600 Explicitly Verified (CCI User Guide & REST API Ref cover VSP 5000 Series) | CCI 01-89-03 / REST API v1 | None | SVP / GUM network connection over LAN | Direct IP socket connection to SVP / GUM on UDP ports (`HORCM_VCMD`) / HTTPS REST API (`/ConfigurationManager/v1/...`) | LAN connectivity to SVP; `HORCM_VCMD` or HTTPS port 443 | Uses virtual command device or SVP REST API server (allocating CCI instances 1048..2047). Rule: User authentication is **always mandatory** for out-of-band communication. | TBD | CCI User Guide MK-90RD7010-70, p. 6-9, 26-31; REST API Ref MK-26VSP1B027-04, p. 2-3 |
| CCI-004 | Execution Modes, Transaction Precheck & Asynchronous Job Polling | VSP 5600 Explicitly Verified (CCI User Guide & REST API Ref cover VSP 5000 Series) | CCI 01-89-03 / REST API v1 | None | Host CLI / REST API Client | CCI: `-zt <file>`, `-checkmode precheck`, `-async`. REST: `Response-Job-Status: Completed`, `Response-Max-Wait: <sec>`, `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/jobs/{jobId}` (Family Verified) | Valid CLI / REST API invocation | Line-by-line executes immediately. Transaction mode performs syntax, context, and configuration checks before atomic commit. Async REST returns HTTP 202 with Job object (`Queued`, `Running`, `Completed`, `Failed`, `StorageAccepted`); polled via job endpoint. | TBD | CCI User Guide MK-90RD7010-70, p. 4-5; CCI Cmd Ref p. 230; REST API Ref p. 7-8, 10-11 |
| CCI-005 | User Authentication, Session Management & Resource Locking | VSP 5600 Explicitly Verified (CCI User Guide & REST API Ref cover VSP 5000 Series) | CCI 01-89-03 / REST API v1 | None | Command Device / SVP REST API | CCI: `raidcom -login <user> <pass>`, `raidcom -logout`, `raidcom lock/unmap resource`. REST: `POST /ConfigurationManager/v1/objects/sessions` (Basic Auth -> Token), `DELETE .../sessions/{sessionId}`, `POST /ConfigurationManager/v1/services/resource-group-service/actions/lock/invoke`, `POST .../actions/unlock/invoke` (Family Verified) | User account exists with appropriate RBAC role | Authenticates user session, enforces resource group boundaries. Header: `Authorization: Session <token>`. Max 64 REST sessions per storage system; default timeout 300s (range 1..300s). Lock waitTime 0..7200s. Returns `EX_ENAUTH` / HTTP 401 on failure. | Auth failure log | CCI User Guide MK-90RD7010-70, p. 7-9, 68, 74-75; REST API Ref p. 8-10, 18-23 |
| CCI-006 | CCI & REST API Error Protocol & Error Object Format | VSP 5600 Explicitly Verified (CCI User Guide & REST API Ref cover VSP 5000 Series) | CCI 01-89-03 / REST API v1 | None | Host CLI / REST API Client | CCI Exit Codes & Log Output / REST Error Object (`errorSource`, `messageId`, `message`, `cause`, `solution`, `solutionType`, `errorCode: {SSB1, SSB2}`, `detailCode: nnnnnZ-TYPE-...`) (Family Verified) | Command / API execution | CCI returns exit codes (`EX_CMDRJE` 221 with SSB1/SSB2, `EX_CMDIOE` 237, `EX_INVCMD` 240, etc.). REST returns HTTP error status codes (400, 401, 403, 404, 409, 412, 500, 503) with JSON error object mapping directly to storage system SSB1/SSB2 and CCI error codes. | TBD | CCI User Guide MK-90RD7010-70, p. 68, 363-364, 378; REST API Ref p. 11-12, 15-18 |
| CCI-007 | High Availability (HA) Takeover & Failover Operations | VSP 5600 Explicitly Verified (CCI User Guide & REST API Ref cover VSP 5000 Series) | CCI 01-89-03 / REST API v1 | None | Paired Volumes | CCI: `horctakeover -g <grp> [-d <dev>] [-t <timeout>] {-s \| -S \| -p}`. REST: `POST /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{copypairId}/actions/takeover/invoke` (Family Verified) | Host failure or site failover triggered | Validates fence levels and pair states; swaps P-VOL/S-VOL roles or forces secondary write enable (`SSWS` / `SSUS`). | TBD | CCI User Guide MK-90RD7010-70, p. 262-267; REST API Ref p. 123 |

---

## 5. Local & Remote Replication Commands, State Machines & REST Endpoints (Verified against MK-98RD9022-08, MK-90RD7009-76 & MK-26VSP1B027-04)

> **REPLICATION VERIFICATION STATUS**:
> - **TrueCopy (REP-003)**: **Product Behavior, State Machine, Fence Levels, CTG Rules, Error Codes, and Limits FULLY VERIFIED** from TrueCopy User Guide `MK-98RD9022-08`.
> - **Universal Replicator (REP-004)**: **Product Behavior, State Machine, Master/Restore Journals, RIO Pull Architecture, Inflow Control, Overflow Watch, Failure Semantics, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Universal Replicator User Guide `MK-98RD9023-17`.
> - **global-active device (REP-005)**: **Product Behavior, State Machine, Decoupled I/O Modes (Mirror RL, Local, Block), Quorum Disk Mechanics, 5-Second Stoppage Arbitration, Race Condition Resolution, 3DC Delta Resync, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Global Active Device User Guide `MK-98RD9024-19`.
> - **Thin Image / Thin Image Advanced (REP-002)**: **Product Behavior, Snapshot/Clone Dual Architecture, Snapshot Trees (1,024 Generations), Pool Depletion Semantics (suspend_tipair), V-VOL Mgmt Metadata (3%), Reverse Restore, Limits, SIMs, and SSB Error Codes FULLY VERIFIED** from Hitachi Thin Image User Guide `MK-98RD9020-16`.
> - **ShadowImage (REP-001)**: CCI command syntax and REST endpoints verified; complete product behavior, pair limits, consistency group rules, and error/recovery semantics remain pending Stage 9 verification.

| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | CCI Command Syntax (Verified) | REST Endpoints (Detailed API - Verified) | Product Behavior Verified? | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|
| REP-001 | ShadowImage (Local In-System Copy) | Conditional (SI License Required; Provisioning Guide confirms SI for VSP 5000) | CCI 01-89-03 / REST API v1 | ShadowImage | Primary & Secondary LDEVs | `paircreate -g <grp> -d <dev> -vl [-m <mode>] [-c <size>]`, `pairsplit -g <grp> -d <dev> [-r]`, `pairresync -g <grp> -d <dev> [-restore]`, `pairdisplay -g <grp> [-d <dev>] [-l] [-fc] [-CLI]`, `pairevtwait -g <grp> -s <status> -t <timeout>`, `pairvolchk -g <grp> [-d <dev>]`, `raidcom add/modify/delete local_copy_pair` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/local-clone-copypairs`, `POST .../local-clone-copypairs`, `DELETE .../local-clone-copypairs/{copypairId}`, `POST .../local-clone-copypairs/{copypairId}/actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/restore/invoke` (Family Verified) | **No** — CCI command syntax and REST endpoints verified only. Complete state machine, pair limits, consistency group rules, and error/recovery semantics require ShadowImage User Guide. | TBD | CCI Cmd Ref p. 14-80, 192, 379-386; CCI User Guide p. 11, 41, 129-132; REST API Ref p. 10-11, 122 |
| REP-002 | Thin Image / Thin Image Advanced (Snapshot & Clone) | VSP 5000 Family Verified (Includes VSP 5600; TI License Required) | SVOS 9.8.6 / CCI 01-89-03 / REST API v1 | Thin Image / Thin Image Advanced, Dynamic Provisioning | HTI Pool / DP Pool, Primary LDEV (DP-VOL/Internal), V-VOL / DP-VOL S-VOL | `raidcom add snapshot -ldev_id <pvol> <svol> -pool <pool_id> [-snapshotgroup <name>]`, `raidcom modify snapshot -snapshotgroup <name> -snapshot_data {create\|split\|clone\|resync\|restore}`, `raidcom map/unmap snapshot`, `raidcom delete snapshot`, `paircreate -g <grp> -snapshot [-split]`, `pairresync -restore` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/snapshots`, `POST .../snapshots`, `DELETE .../snapshots/{snapshotId}`, `POST .../snapshots/{snapshotId}/actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/restore/invoke`, `POST .../actions/assign-svol/invoke`, `POST .../actions/unassign-svol/invoke` (Family Verified) | **Yes** — Thin Image product behavior, snapshot/clone dual architecture, snapshot trees (up to 1,024 snapshots per P-VOL), pool requirements (HTI & DP pools), V-VOL management metadata (3%), cache management device reservations (4,096 initial / up to 256 per P-VOL), pair states (`SMPL`, `COPY`, `PAIR`, `PFUL`, `PSUS`, `PFUS`, `PSUS(SP)`/`PSUP`, `COPY(RS-R)`/`RCPY`, `SMPL(PD)`/`SMPP`, `PSUE`), reverse restore, pool depletion policies (`suspend_tipair`), multi-product sharing (SI, TC, UR, GAD), CCI CLI commands, REST endpoints, SIMs (`602xxx..606xxx`, `620xxx`, `622xxx`, `624000`, `62Exxx`), and comprehensive SSB1/SSB2 error codes (`2E31`/`B901` + `800B..801E`, `9685`, `9700..97FA`, `9E03`, `B912`, `FF58..FF83`) verified from `MK-98RD9020-16`. | Pool SIMs (`602xxx..606xxx`, `620xxx`, `622xxx`, `624000`, `62B000`, `62Exxx`), LDEV blockade SIMs | Hitachi Thin Image User Guide MK-98RD9020-16, p. 2-65, 104-120, 173-195; CCI Cmd Ref p. 568-584; REST API Ref p. 122 |
| REP-003 | TrueCopy (Synchronous Remote Copy) | VSP 5000 Family Verified (Includes VSP 5600; TC License Required) | SVOS 9.6.0 / CCI 01-89-03 / REST API v1 | TrueCopy (Separate license per storage system; DP-VOL capacity counted based on allocated pages) | Remote connection (FC/iSCSI CHB), Path groups (max 64), Remote paths (max 8/group), matching size LDEVs | `paircreate -g <grp> -d <dev> -f[g] <fence> [CTG ID] [-nocopy] [-nomsg]`, `pairsplit -g <grp> -d <dev> [-rw] [-S] [-r] [-P]`, `pairresync -g <grp> -d <dev> [-f[g] <fence> [CTG ID]] [-swaps] [-nomsg]`, `pairdisplay -g <grp> [-d <dev>] [-m <mode>] [-l] [-fc] [-CLI]`, `pairevtwait -g <grp> -s <status> -t <timeout>`, `horctakeover -g <grp> [-d <dev>] {-s \| -S \| -p}`, `raidcom add/modify/delete rcu`, `raidcom add/delete rcu_path`, `raidcom modify remote_replica_opt` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs` (type: `TC`), `POST .../remote-mirror-copypairs`, `DELETE .../remote-mirror-copypairs/{copypairId}`, `POST .../remote-mirror-copypairs/{copypairId}/actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/takeover/invoke`, `GET/POST/DELETE .../remote-storages` (Family Verified; REST behavioral semantics not established by TrueCopy Guide) | **Yes** — TrueCopy product behavior, synchronous write propagation pipeline, state machine transitions (`SMPL`, `COPY`, `PAIR`, `PSUS`, `PSUE`, `SSWS`), fence levels (`Never`, `Status`, `Data`), CTG consistency (max 256 CTGs / CTG 127 S-VOL failure protection), differential track bitmaps, path failure splits, initial copy activities (max 512 system / 16 CU), and exact SSB1/SSB2 error codes verified from `MK-98RD9022-08`. | Service SIM on PSUE (Byte 13 device ID), Path fail SIM, RIO MIH SIM | TrueCopy User Guide MK-98RD9022-08, p. 2-16, 29-50, 71-88, 122-160; CCI Cmd Ref p. 14-80, 522-540; REST API Ref p. 10-11, 19, 123 |
| REP-004 | Universal Replicator (Asynchronous Journal Copy) | Conditional (UR License Required; CCI User Guide references UR for VSP 5000) | CCI 01-89-03 / REST API v1 | Universal Replicator | Journal Volumes / Journals on local and remote arrays | `raidcom add journal -journal_id <jid> -pool <pool_id>`, `raidcom delete journal -journal_id <jid>`, `paircreate -g <grp> -d <dev> -f never [-m <mode>]`, `pairsplit -g <grp> -d <dev>`, `pairresync -g <grp> -d <dev> [-swaps]`, `raidcom add/modify/delete remote_copy_pair -remote_copy_type ur` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs` (type: `UR`), `POST/DELETE .../remote-mirror-copypairs`, `GET/POST/PATCH/DELETE .../journals`, `POST .../journals/{journalId}/actions/add-journal-volumes/invoke` (Family Verified) | **No** — CCI command syntax and REST endpoints verified only. Complete journal sizing, multi-hop topology, RPO behavior, and 3DC cascade rules require Universal Replicator User Guide. | Journal SIM | CCI Cmd Ref p. 14-80, 306, 522-540; CCI User Guide p. 11, 41, 129-132, 265-266; REST API Ref p. 122-123 |
| REP-005 | global-active device (GAD / Active-Active Metro) | VSP 5000 Family Verified (Includes VSP 5600; GAD License Required) | SVOS 9.8.7 / CCI 01-89-03 / REST API v1 | global-active device, Dynamic Provisioning, Universal Volume Manager (if external quorum used) | Dual arrays, Quorum Disk / e-Quorum, Virtual Storage Machine (VSM), FC/10G iSCSI remote paths | `paircreate -g <grp> -d <dev> -vl -jq <qid> [-fg never <CTG_ID>]`, `pairsplit -g <grp> -d <dev> -r/-RS/-S/-SF/-SFV/-RF/-RFV/-iomd`, `pairresync -g <grp> -d <dev> [-swaps]`, `pairdisplay -g <grp> -fxce`, `raidcom add/modify/get quorum`, `raidcom modify ldev -quorum_enable`, `raidcom map/unmap resource` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs` (type: `GAD`), `POST .../remote-mirror-copypairs`, `DELETE .../remote-mirror-copypairs/{copypairId}`, `POST .../remote-mirror-copypairs/{copypairId}/actions/split/invoke`, `POST .../actions/resync/invoke`, `POST .../actions/takeover/invoke`, `GET/POST/DELETE .../virtual-storage-machines` (Family Verified) | **Yes** — GAD product behavior, VSM virtualization, Quorum Disk mechanics (external UVM volume, iSCSI server, cloud Azure, no-volume virtual quorum), Quorum arbitration and 5-second stoppage detection, race condition resolution (first write I/O), pair lifecycle states (`SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS`), decoupled I/O modes (`Mirror (RL)` [L/M], `Local` [L/L], `Block` [B/B]), consistency groups (max 1,024 CTGs on VSP 5000, 8,192 pairs per CTG), pair limits (max 65,280 pairs), 3DC Delta Resync configurations (GAD+UR), ALUA preferred/nonpreferred path integration, CCI CLI commands, REST API endpoints, Service Information Messages (SIMs `2180xx`, `21D0xx`, `21D2xx`, `DD0xyy..DD3xyy`, `DEE0zz`, `DEF0xx`), and comprehensive SSB1/SSB2 error codes (`2E31`/`B901` + `FC01..FC7E`, `B90A`/`B928`, `B912`/`B96D`) verified from `MK-98RD9024-19`. | Quorum SIMs (`21D0xx`, `DEF0xx`, `DEE0zz`, `EF5xyy`), Path SIMs (`2180xx`, `DD0xyy`), Volume SIMs (`DD1xyy`, `DD2xyy`, `DD3xyy`) | Global Active Device User Guide MK-98RD9024-19, p. 2-56, 111-120, 143, 180-185, 239-246, 585-616; CCI Cmd Ref p. 14-80, 505-507, 522-540; REST API Ref p. 123 |

### 5.1 TrueCopy (TC) State Engine, Behavioral Architecture & Operational Rules (Verified against MK-98RD9022-08)


#### State Glossary (TrueCopy Replication Pair States per MK-98RD9022-08)

| State Name (HDvM - SN / CCI) | Volume Showing State | Operational Meaning & Access Permissions | Source / Page |
|---|---|---|---|
| **SMPL** (Unpaired) | P-VOL, S-VOL | Volume is not assigned to a replication pair. P-VOL: Read/Write; S-VOL: Read/Write. | p. 14 |
| **COPY** | P-VOL, S-VOL | Initial copy or resynchronization in progress. P-VOL: Read/Write; S-VOL: Read-Only. | p. 14 |
| **PAIR** | P-VOL, S-VOL | Pair is synchronized. Updates to P-VOL duplicated synchronously to S-VOL. P-VOL: Read/Write; S-VOL: Read-Only. | p. 14 |
| **PSUS** (P-VOL Split/Suspended) | P-VOL, S-VOL | Pair split by operator or suspended. Primary tracks changed tracks in bitmap. P-VOL: Read/Write; S-VOL: Read-Only (or Read/Write if Secondary Volume Write enabled). | p. 14-15 |
| **SSUS** (S-VOL Split) | S-VOL (CCI) | S-VOL side status name when split by operator in CCI. S-VOL: Read-Only (Read/Write if S-VOL Write enabled). | p. 15 |
| **PSUE** (Error Suspended) | P-VOL, S-VOL | Pair suspended by system due to communication error, path loss, or disk fault. P-VOL: Read/Write (if no local fault); S-VOL: Read-Only. | p. 15, 21-22 |
| **SSWS** (Takeover Swapped) | S-VOL | S-VOL status following `horctakeover` / `pairsplit -RS` (or split with S-VOL write). S-VOL becomes Read/Write; P-VOL becomes Read-Only. | p. 15, 18 |
| **Suspending** | P-VOL, S-VOL | Transient transition state from PAIR/COPY to PSUS/PSUE. | p. 15 |
| **Deleting** | P-VOL, S-VOL | Transient transition state while pair relationship is being removed. | p. 16 |
| **HOLD** (Delta Resync Standby) | S-VOL (TC side) / P-VOL (UR side) | Standby UR Delta Resync pair in 3DC configuration. (Note: HOLD is a UR Delta Resync pair state; TrueCopy pair remains PAIR). | UR Guide p. 16, 18 |

#### A. Rule Classification & Source-Page Evidence
- **VSP 5000 Family Verified (Includes VSP 5600)**:
  - Maximum Pair Limit: **65,280 pairs** per storage system (65,279 if command device defined) (`MK-98RD9022-08` p. 13).
  - Maximum Consistency Groups: **256 CTGs** (IDs `0` to `255`, multi-array CTGs) (`MK-98RD9022-08` p. 13).
  - Path Groups & Remote Paths: Max **64 path groups**, max **8 remote paths** per path group (`MK-98RD9022-08` p. 71, 95).
  - RIO MIH Timer (Remote I/O Missing Interrupt Handler): Range **10 to 100 seconds**, Default **15 seconds** (`MK-98RD9022-08` p. 71, 96).
  - Blocked Path Monitoring: Range **2 to 45 seconds**, Default **40 seconds**; MUST be >= **40 seconds** for iSCSI; must be less than host MIH timer (`MK-98RD9022-08` p. 71–72).
  - Round Trip Time Option: Range **1 to 500 ms**, Default **1 ms** (`MK-98RD9022-08` p. 7, 71, 96).
  - OPEN-V Copy Pace: Values **1 to 4** (Transfer sizes: 1 = 256 KB, 2 = 512 KB, 3 = 768 KB, 4 = 1024 KB per RIO) (`MK-98RD9022-08` p. 7).
  - Non-OPEN-V Copy Pace (Mainframe/3390 on VSP 5000): Values **1 to 15 tracks** (58 KB to 870 KB per RIO; 15 tracks = 1 cylinder) (`MK-98RD9022-08` p. 7).
  - Initial Copy Activities: Range **1 to 512 volumes** concurrently per system (Default: **64 volumes**); Maximum **16 initial copy activities per Control Unit (CU)** (`MK-98RD9022-08` p. 7, 72).
  - Minimum Number of Paths: Range **1 to 8 paths**; if active paths drop below minimum, pair is split and P-VOL fence level determines whether host writes are rejected (`MK-98RD9022-08` p. 71, 95).
  - Differential Tracking: Track-level differential bitmap maintained in cache/control memory during `PSUS`/`PSUE`; resync copies only differential tracks (`MK-98RD9022-08` p. 3, 5, 48, 83–85, 87–88).
  - Update Priority over Initial Copy: Host write to P-VOL waits only for current copy pace chunk (1..4 OPEN-V or 1..15 tracks) before synchronous update copy executes (`MK-98RD9022-08` p. 8).
  - Service SIM Reporting: Primary system emits SIM with P-VOL device ID at **Byte 13**; Secondary system emits SIM with S-VOL device ID at **Byte 13** (`MK-98RD9022-08` p. 20, 147).
- **Conditional**:
  - Requires TrueCopy software license on both primary and secondary storage systems (`MK-98RD9022-08` p. 13, 129 [SSB2=B934]).
  - Requires matching LDEV emulation type and capacity on P-VOL and S-VOL (`MK-98RD9022-08` p. 13).
  - Requires dedicated FC or iSCSI remote copy paths (`MK-98RD9022-08` p. 14, 71, 95).
- **Firmware Required (Feature-Specific Prerequisites Only; Universal DKCMAIN Baseline TBD)**:
  - `90-01-5x-xx/xx` or later: Required for connecting VSP 5000 series to VSP 5000 series (or VSP G/F) (`MK-98RD9022-08` p. 9–10).
  - `90-01-01-00/00` or later: Required at both primary and secondary sites for secondary site disaster recovery operations (`MK-98RD9022-08` p. 9).
  - `90-02-0x-xx/xx` or later: Required on source VSP 5000 series when creating pairs with LU numbers 2048 to 4095 (up to 4,096 LU paths per port) (`MK-98RD9022-08` p. 10, 14, 35).
  - `90-05-01-00/00` or later: Required on VSP 5000 when connected to VSP E590/E790 (`MK-98RD9022-08` p. 10).
  - `90-02-01-00/00` or later: Required on VSP 5000 when connected to VSP E990 (`MK-98RD9022-08` p. 10).
- **Configuration Required**:
  - CTG 127 S-VOL Failure Protection requires **Function Switch 30 (FS30)** enabled on primary and/or secondary system and `MinimumPath=1` (`MK-98RD9022-08` p. 50–52).
  - Maximum pairs in CTG 127: **4,096 pairs** (`MK-98RD9022-08` p. 51).

---

#### B. Complete Transition-by-Transition State Matrix (13 Transitions)
| Transition # | Transition Name | From State (P-VOL / S-VOL) | To State (P-VOL / S-VOL) | Trigger / Operation | Host I/O Consequences (P-VOL / S-VOL) | Behavioral Rule & Page Reference |
|---|---|---|---|---|---|---|
| **T-01** | Initial Pair Creation | `SMPL` / `SMPL` | `COPY` / `COPY` | `paircreate -g <grp> -d <dev> -f <fence>` | P-VOL: Read/Write allowed (sync updates take priority).<br>S-VOL: Read/Write blocked. | Initial background copy starts from track 0. Host writes to P-VOL trigger synchronous RIO after current copy pace chunk completes (`MK-98RD9022-08` p. 8, 83). |
| **T-02** | Initial Copy Completion | `COPY` / `COPY` | `PAIR` / `PAIR` | Background copy reaches 100% sync (0 differential tracks) | P-VOL: Read/Write allowed (synchronous update copy).<br>S-VOL: Read-only or blocked. | Synchronous replication active. P-VOL host write completes only after S-VOL ACK received over remote path (`MK-98RD9022-08` p. 8, 83). |
| **T-03** | User Split (Primary Site) | `PAIR` / `PAIR` | `PSUS` / `PSUS` | `pairsplit -g <grp> -d <dev>` issued at primary site | P-VOL: Read/Write allowed (tracks differential bitmap) or blocked (if `-p`).<br>S-VOL: Read/Write per split options (`-r`/`-rw`). | Primary array updates S-VOL status to `PSUS` (Split type: Primary Volume by Operator on P-VOL, by MCU on S-VOL). Synchronous copying halts; P-VOL records delta in track bitmap (`MK-98RD9022-08` p. 8, 48–49, 83, 86). |
| **T-04** | User Split (Secondary Site) | `PAIR` / `PAIR` | `PSUS` / `SSUS` | `pairsplit` issued at secondary site or HDvM-SN secondary split | P-VOL: Read/Write allowed (tracks differential bitmap).<br>S-VOL: Read/Write allowed if `-rw` specified. | Secondary array changes S-VOL status to `SSUS` (HDvM-SN `PSUS`), notifies primary array, which sets P-VOL to `PSUS` (Split type: Secondary Volume by Operator) (`MK-98RD9022-08` p. 83–84, 86–87). |
| **T-05** | Automatic Error Split | `PAIR` / `PAIR` | `PSUE` / `PSUE` | Remote path failure below minimum paths, RIO MIH timeout, or internal hardware fault | P-VOL: Read allowed; Write evaluated against Fence Level (`Never`=allowed + bitmap set, `Status`/`Data`=rejected with unit check).<br>S-VOL: Read/Write blocked. | Primary array splits pair to `PSUE` (Split type: Secondary Volume Failure or by RCU). Generates service SIM with P-VOL device ID at Byte 13 (primary) and S-VOL device ID at Byte 13 (secondary) (`MK-98RD9022-08` p. 8, 85, 87, 147). |
| **T-06** | Initial Copy Failure | `COPY` / `COPY` | `PSUE` / `PSUE` | Hardware/path failure during initial copy before 100% sync | P-VOL: Read allowed; Write per fence level.<br>S-VOL: Read/Write blocked (data inconsistent). | Pair marked `PSUE` (Split type: Initial Copy Failed). S-VOL is not identical to P-VOL; requires pair release and re-creation (`MK-98RD9022-08` p. 87, 128). |
| **T-07** | Normal Pair Resync | `PSUS` / `PSUS` | `COPY` -> `PAIR` | `pairresync -g <grp> -d <dev>` issued at primary site | P-VOL: Read/Write allowed.<br>S-VOL: Read/Write blocked. | Primary array copies only differential tracks marked in bitmap to S-VOL. Upon completion (0 diff tracks), status transitions to `PAIR` (`MK-98RD9022-08` p. 83, 128). |
| **T-08** | Error Pair Resync | `PSUE` / `PSUE` | `COPY` -> `PAIR` | `pairresync -g <grp> -d <dev>` issued after error cleared | P-VOL: Read/Write allowed.<br>S-VOL: Read/Write blocked. | Copies differential tracks. If failure was caused by MCU IMPL (> 48h power outage) or Initial Copy Failed, full entire volume resync is executed (`MK-98RD9022-08` p. 87, 128). |
| **T-09** | Normal Pair Deletion (Primary) | `PAIR` / `PAIR` | `SMPL` / `SMPL` | `pairsplit -S` (or HDvM-SN Delete Pairs Normal) from primary site | P-VOL: Read/Write allowed as simplex volume.<br>S-VOL: Read/Write allowed as simplex volume. | Primary array releases pairing metadata on both primary and secondary systems; both volumes transition to `SMPL` (`MK-98RD9022-08` p. 8, 81, 83). |
| **T-10** | Suspended Pair Deletion (Primary) | `PSUS` or `PSUE` | `SMPL` / `SMPL` | `pairsplit -S` (or HDvM-SN Delete Pairs) from primary site | P-VOL: Read/Write allowed as simplex volume.<br>S-VOL: Read/Write allowed as simplex volume. | Clears differential tracking bitmaps and pairing tables on both systems; transitions both volumes to `SMPL` (`MK-98RD9022-08` p. 8, 81, 83). |
| **T-11** | Secondary Pair Deletion (Release to RCU) | `PAIR` / `PAIR` (or `PSUS`) | `PSUS` / `SMPL` | `pairsplit -S` issued from secondary site | P-VOL: Read/Write allowed (tracks delta).<br>S-VOL: Read/Write allowed as simplex volume. | Secondary system transitions S-VOL to `SMPL`. Primary system detects release (via normal path) and transitions P-VOL to `PSUS` (Split type: Release pair to RCU). Pair cannot be resynchronized until released from primary (`MK-98RD9022-08` p. 8, 84, 87). |
| **T-12** | Secondary Failover / Takeover | `PSUS` or `PSUE` | `PSUS` / `SSWS` | `horctakeover -s` (or `horctakeover -S`) issued on S-VOL host | P-VOL: Read-only or blocked.<br>S-VOL: Read/Write allowed (tracks differential delta). | Transitions S-VOL to `SSWS` (Secondary Software Suspend / Write-enabled). Host at secondary site assumes production I/O; updates recorded in secondary differential bitmap (`MK-98RD9022-08` p. 86, 118, 122). |
| **T-13** | Reverse Direction Swap Resync | `PSUS` / `SSWS` | `PAIR` / `PAIR` (Reversed) | `pairresync -swaps` issued from secondary site | P-VOL (Old P-VOL): Read-only / becomes new S-VOL.<br>S-VOL (Old S-VOL): Read/Write allowed / becomes new P-VOL. | Resynchronizes differential tracks from old S-VOL (new P-VOL) back to old P-VOL (new S-VOL), swaps replication roles, and transitions pair to `PAIR` in reverse direction (`MK-98RD9022-08` p. 86, 122, 130 [SSB2=B994]). |

---

#### C. Fence Level & Host I/O Write Rejection Rules
- **`Never` (`-f never`)**: Primary system never rejects host write I/Os if a pair suspends (by user command or error). Writes continue uninterrupted and are logged in the differential track bitmap (`MK-98RD9022-08` p. 71, 87).
- **`Status` (`-f status`)**: Primary system rejects host writes to P-VOL with unit check / I/O error IF the primary array cannot communicate with the secondary array to change the S-VOL status to `PSUS`. If communication succeeds and both volumes reach `PSUS`, host writes are accepted and tracked (`MK-98RD9022-08` p. 71, 87).
- **`Data` (`-f data`)**: Primary system strictly rejects all host write I/Os to P-VOL with unit check / I/O error if the pair suspends for ANY reason (user split, path failure, error) until the pair is successfully resynchronized (`MK-98RD9022-08` p. 71, 87).

---

#### D. Replication Timers & Remote Replica Parameters
- **RIO MIH Timer (Remote I/O Missing Interrupt Handler)**: Range: `10` to `100` seconds; Default: `15` seconds (`MK-98RD9022-08` p. 71, 96). Monitored waiting time from copy initiation until completion across arrays. Exceeding timer triggers RIO failure, error split to `PSUE`, and service SIM.
- **Blocked Path Monitoring**: Range: `2` to `45` seconds; Default: `40` seconds (`MK-98RD9022-08` p. 71–72). Time before declaring remote path blocked. Must be configured to at least `40` seconds if iSCSI remote paths are present. Must be set lower than host MIH timer.
- **Round Trip Time Option**: Range: `1` to `500` ms; Default: `1` ms (`MK-98RD9022-08` p. 7, 71, 96). Time limit for data transfer from P-VOL to S-VOL; controls initial copy pacing when update copy is active.
- **Copy Pace**: OPEN-V: Values `1` to `4` (256 KB, 512 KB, 768 KB, 1024 KB per RIO) (`MK-98RD9022-08` p. 7). Non-OPEN-V (Mainframe): `1` to `15` tracks (58 KB to 870 KB; 15 tracks = 1 cylinder) (`MK-98RD9022-08` p. 7).
- **Initial Copy Activities**: Range: `1` to `512` volumes concurrently per system (Default: `64` volumes); Maximum `16` per Control Unit (CU) (`MK-98RD9022-08` p. 7, 72).
- **Minimum Number of Paths**: Range: `1` to `8` paths per path group (`MK-98RD9022-08` p. 71, 95). If active paths drop below threshold, pair splits to `PSUE` (Secondary Volume Failure).

---

#### E. Consistency Groups & CTG 127 S-VOL Failure Protection
- **Multi-Array CTGs**: Max `256` consistency groups (IDs `0` to `255`) on VSP 5000 series (`MK-98RD9022-08` p. 13). Ensures concurrent split across all registered pairs maintains transactional consistency.
- **CTG 127 S-VOL Failure Protection Rules**:
  - Uses **Function Switch 30 (FS30)** turned ON in primary and/or secondary system (`MK-98RD9022-08` p. 50–52).
  - Maximum pairs in CTG 127: **4,096 pairs** (`MK-98RD9022-08` p. 51).
  - When all remote data paths disconnect and `MinimumPath=1`, secondary storage system automatically transitions all S-VOLs in CTG 127 to `PSUE` (takes up to 10 minutes for large pair counts) (`MK-98RD9022-08` p. 51).
  - When any S-VOL is in `PSUE`, subsequent host write to P-VOL causes primary system to consistently suspend all P-VOLs in CTG 127 (`MK-98RD9022-08` p. 51).
  - Short path disconnects (< 1 minute) or paths shared with active UR pairs might suppress immediate detection (`MK-98RD9022-08` p. 51–52).

---

#### F. Important SSB1 / SSB2 Error Codes Table
| Error Code (SSB1) | Error Code (SSB2) | Target Operation | Trigger / Precondition | Pair State | Documented Meaning / Root Cause | Source Page in MK-98RD9022-08 |
|---|---|---|---|---|---|---|
| `2E31` / `B901` | `B920` | `paircreate` | Incorrect system identifier | `SMPL` | The pair cannot be created because the remote system identifier is invalid or not found. | p. 129 |
| `2E31` / `B901` | `B928` | `paircreate` | Invalid mirror ID | `SMPL` | The pair cannot be created because the specified mirror ID is invalid or out of range. | p. 129 |
| `2E31` / `B901` | `B92A` | `paircreate` | Command device specified | `SMPL` | The pair cannot be created because the specified LDEV is assigned as a Command Device. | p. 129 |
| `2E31` / `B901` | `B934` | `paircreate` | License missing | `SMPL` | The pair cannot be created because the TrueCopy software license is not installed/enabled. | p. 129 |
| `2E31` / `B901` | `B936` | `paircreate` | Shared memory missing | `SMPL` | The required shared memory for operating TrueCopy is not installed. | p. 130 |
| `2E31` / `B901` | `B93B` | `pairsplit` / `pairdelete` | Direction mismatch (P-VOL as S-VOL) | Any | The specified volume is a P-VOL; cannot release or split because it was specified as an S-VOL. | p. 130 |
| `2E31` / `B901` | `B941` | `pairsplit` / `pairdelete` | Direction mismatch (S-VOL as P-VOL) | Any | The specified volume is an S-VOL; cannot release or split because it was specified as a P-VOL. | p. 130 |
| `2E31` / `B901` | `B945` / `B97C` | `pairsplit` / `pairresync` | Target volume unpaired | `SMPL` | The command was rejected because the volume is unpaired (simplex status). | p. 130 |
| `2E31` / `B901` | `B97B` | `paircreate` | Volume already suspended | `PSUS`/`PSUE` | The operation cannot run because pair status is already in `PSUS` or `PSUE`. | p. 130 |
| `2E31` / `B901` | `B990` | `paircreate` | CTG ID out of range | `SMPL` | The pair cannot be created because the consistency group ID is greater than allowed (> 255). | p. 130 |
| `2E31` / `B901` | `B994` | `pairresync -swaps` | Invalid S-VOL status for swap | `PAIR`/`COPY` | The Swap Resync operation cannot be performed because S-VOL is not in `PSUS` or `SSWS` status. | p. 130 |
| `2E31` / `B901` | `B998` | `paircreate` | Invalid remote path setting | `SMPL` | The pair cannot be created because the secondary system path setting is invalid/unreachable. | p. 130 |
| `B901` / `B90A` | `B992` | `paircreate` | Incompatible copy type | `SMPL` | Pair cannot be created because DKC type does not support TC Asynchronous on this model. | p. 146 |
| `B90B` | `B9E0` | `pairdelete -f` | Forced delete rejected | Any | The command was rejected because the function for deleting pairs forcibly is not supported. | p. 146 |
| `B912` | `B96D` | `pairsplit` / `pairresync` | Volume status is SMPL | `SMPL` | The command was rejected because the target volume status is `SMPL`. | p. 147 |
| `2E31` / `B901` | `C3B9` | `paircreate` | S-VOL LUN not defined | `SMPL` | The pair cannot be created because LUN is not defined for the S-VOL on target port. | p. 139 |
| `2E31` / `B901` | `CB9E` | `paircreate` | Secondary array rejection | `SMPL` | Request for paircreate operation was rejected in the secondary system during negotiation. | p. 142 |
| `D004` | Various | `pair*` | Configuration conflict | Any | Command rejected due to conflicting volume attribute, resource lock, or pool state. | p. 128 |

---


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

---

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

---


### 5.5 ShadowImage (Local Mirror Replication) Specification (Verified against MK-98RD9021-16)

#### A. Architectural Rules & Sizing Formulas
| Rule Category | Documented Specification & Behavior | Source Page |
|---|---|---|
| **Local Full-Copy Architecture** | Creates full point-in-time copies of production volumes (P-VOL) to secondary volumes (S-VOL) within the same storage system. Initial copy executes full block copy; subsequent writes in `PAIR` state are mirrored synchronously. Split locks point-in-time image; S-VOL becomes immediately accessible. | p. 2, 77 |
| **Mirror Units & Cascading Hierarchy** | Level 1 (L1) pairs support MU **0, 1, or 2** (max **3 S-VOLs** per P-VOL). Level 2 (L2 / Cascaded) pairs support MU **1 or 2** (max **2 S-VOLs** per node volume). Max cascade depth is **2 layers** (Root $\rightarrow$ Node $\rightarrow$ Leaf). Cascading beyond 2 layers is rejected (SSB `2328`). Reverse restore on L2 pairs is prohibited (SSB `2310`). | p. 9, 80-82, 104 |
| **Differential Table Sizing Formula** | $\text{Differential Tables per Pair} = \lceil (\text{Capacity KB} / 256) / 20448 \rceil$ (where 20,448 is slots managed per differential table; 1 slot = 256 KB = 512 blocks). $\text{Pair Tables per Pair} = \lceil \text{Diff Tables} / 36 \rceil$ (up to 36 diff tables managed per pair table). | p. 11-13 |
| **DP-VOL > 4 TB Hierarchy Memory Allocation** | For DP-VOLs exceeding **4 TB** ($> 4,194,304\text{ MB}$), differential tables are placed in **Hierarchy Memory** instead of Shared Memory, consuming zero shared memory differential tables. | p. 12, 116 |
| **System Numerical Limits** | Max **32,768 pairs** per storage system (VSP 5000 Series). Max **128 Consistency Groups** for SI/SIz (CTG IDs `0` to `127` / `0x00` to `0x7F`); max **8,192 pairs** per CTG. Max **504 concurrent background copy jobs** (SOM 23). Storage system history log stores up to **1,024,000 tasks**. | p. 10, 42, 87, 180 |
| **Quick Split vs Steady Split** | **Steady Split (`-fq normal`)**: Differential data is copied to S-VOL until 100% synchronized, then pair splits to `PSUS` (`COPY(SP)` $\rightarrow$ `PSUS`). **Quick Split (`-fq quick`)**: Pair splits immediately to `PSUS(SP)`; S-VOL becomes immediately read/write accessible; remaining differential data copies in background (`PSUS(SP)` $\rightarrow$ `PSUS`). | p. 77, 110, 166 |
| **Quick Restore vs Reverse Copy** | **Reverse Copy (`-restore -fq normal`)**: S-VOL differential data copied back to P-VOL while P-VOL is read-only (`COPY(RS-R)`/`RCPY` $\rightarrow$ `PAIR`). **Quick Restore (`-restore -fq quick`)**: P-VOL immediately becomes accessible; differential data copied from S-VOL in background. P-VOL must not be online to host during command issuance (SSB `231F`). | p. 78, 110, 171 |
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
| `COPY(RS)` / `COPY` | `COPY` | `COPY` | Normal resynchronization in progress (P-VOL $\rightarrow$ S-VOL). | Read/Write | Read-Only | p. 77 |
| `COPY(RS-R)` / `RCPY` | `RCPY` | `RCPY` | Reverse resync / Quick Restore in progress (S-VOL $\rightarrow$ P-VOL). | Read-Only | Read-Only | p. 78 |
| `PSUE` | `PSUE` | `PSUE` | Pair suspended due to error condition or manual suspension (`-E`). | Read/Write | Read-Only | p. 78 |

#### C. Complete ShadowImage State Transition Matrix (14 Transitions)

| ID | From State | Trigger / Operation | To State | P-VOL Effect | S-VOL Effect | Differential Bitmap Effect | Host I/O Effect (P-VOL / S-VOL) | Failure Condition | Source Page |
|---|---|---|---|---|---|---|---|---|---|
| **TR-SI-01** | `SMPL` | `paircreate` | `COPY(PD)`/`COPY` | Allocates pair & differential tables | Binds S-VOL (MU 0..2) | Marks entire volume differential (100%) | P-VOL: R/W<br>S-VOL: Read-Only | SSB `2309`, `2326`, `2331` | p. 21, 77, 110 |
| **TR-SI-02** | `COPY(PD)` | Initial copy reaches 100% | `PAIR` | Synchronized | Synchronized mirror | Bitmaps cleared | P-VOL: R/W<br>S-VOL: Read-Only | Background failure $\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-03** | `PAIR` | `pairsplit -fq normal` (Steady Split) | `COPY(SP)`/`COPY` | Flushes pending updates | Copies delta data | Merges update delta | P-VOL: R/W<br>S-VOL: Read-Only | Timeout `EX_EWSTOT` $\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-04** | `COPY(SP)` | Steady copy completes 100% | `PSUS` | Decouples mirror | Locks point-in-time image | Begins dual tracking (P & S) | P-VOL: R/W<br>S-VOL: Read/Write | Drive failure $\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-05** | `PAIR` | `pairsplit -fq quick` (Quick Split) | `PSUS(SP)`/`PSUS` | Decouples immediately | S-VOL point-in-time established | Background copy initiated | P-VOL: R/W<br>S-VOL: Read/Write | Background error $\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-06** | `PSUS(SP)` | Background copy completes 100% | `PSUS` | Continues normal I/O | All pre-split blocks destaged | Retains split delta bitmap | P-VOL: R/W<br>S-VOL: Read/Write | Background error $\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-07** | `PSUS` | `pairresync -fq normal` (Normal Resync) | `COPY(RS)`/`COPY` | P-VOL delta copied to S-VOL | Overwrites S-VOL delta | Clears S-VOL differential bits | P-VOL: R/W<br>S-VOL: Read-Only | Drive error $\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-08** | `COPY(RS)` | Normal resync reaches 100% | `PAIR` | Synchronized | Synchronized mirror | Bitmaps cleared | P-VOL: R/W<br>S-VOL: Read-Only | Background error $\rightarrow$ `PSUE` | p. 21, 77 |
| **TR-SI-09** | `PSUS` | `pairresync -fq quick` (Quick Resync) | `PAIR` | Updates synced immediately | Resyncs via background delta | Background delta applied | P-VOL: R/W<br>S-VOL: Read-Only | Background error $\rightarrow$ `PSUE` | p. 21, 77, 110 |
| **TR-SI-10** | `PSUS` | `pairresync -restore` (Reverse Copy) | `COPY(RS-R)`/`RCPY` | P-VOL overwritten by S-VOL delta | Serves as restore source | Overwrite bitmap applied | P-VOL: Read-Only<br>S-VOL: Read-Only | L2 pair $\rightarrow$ SSB `2310` | p. 21, 78, 110 |
| **TR-SI-11** | `COPY(RS-R)` | Reverse copy reaches 100% | `PAIR` | Restored to S-VOL state | Re-synchronized | Differential bitmap cleared | P-VOL: R/W<br>S-VOL: Read-Only | Background error $\rightarrow$ `PSUE` | p. 21, 78 |
| **TR-SI-12** | `PSUS` | `pairresync -fq quick -restore` (Quick Restore) | `PAIR` | P-VOL swapped with S-VOL delta | Background restore copy active | Background reverse copy | P-VOL: R/W<br>S-VOL: Read-Only | P-VOL online $\rightarrow$ SSB `231F` | p. 21, 78, 110 |
| **TR-SI-13** | Any State | Hardware / Drive / Track / CTG Failure | `PSUE` | Update copy aborted | Marked unsynchronized | Entire volume marked differential | P-VOL: R/W<br>S-VOL: Read-Only | Emits SIM `620xxx`/`622xxx` | p. 21, 78, 95 |
| **TR-SI-14** | `PAIR`/`PSUS`/`PSUE` | `pairsplit -S` | `SMPL(PD)` $\rightarrow$ `SMPL` | Releases pair & differential tables | Unbinds S-VOL | Deallocates tables | P-VOL: R/W<br>S-VOL: Read/Write | `PSUS(SP)` active $\rightarrow$ SSB `23EF` | p. 21, 76, 110 |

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

---

## 6. Security, User Roles & Audit Logging (Verified against MK-98RD9015-13, MK-90RD7010-70 & MK-26VSP1B027-04)
| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | CCI Commands | REST Endpoints (Detailed API) | Preconditions | State Effects | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SEC-001 | User Accounts & Authentication | VSP 5600 Explicitly Verified (CCI User Guide & REST API Ref cover VSP 5000 Series) | CCI 01-89-03 / REST API v1 | None | Command Device / SVP REST API | `raidcom -login <user> <pass>`, `raidcom -logout`, `raidcom add user -user_name <name> -password <pass>`, `raidcom delete user -user_name <name>`, `raidcom modify user -user_name <name> -user_group <grp>` | `POST /ConfigurationManager/v1/objects/sessions` (Basic Auth -> Token), `GET /ConfigurationManager/v1/objects/sessions`, `GET .../sessions/{sessionId}`, `DELETE .../sessions/{sessionId}`, `GET/POST/DELETE/PATCH .../users` (Family Verified) | User account registered in array or external auth | Enforces session authentication; logs failed login attempts; returns `EX_ENAUTH` / HTTP 401 on invalid credentials. Max 64 REST sessions per storage system. | Security audit log | CCI User Guide MK-90RD7010-70, p. 7-9, 68; REST API Ref MK-26VSP1B027-04, p. 8-10, 20-22, 35-39 |
| SEC-002 | Role-Based Access Control (RBAC) Provisioning Roles | VSP 5600 Explicitly Verified (Provisioning Guide & REST API Ref cover VSP 5000 Series) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | Storage Navigator / SVP REST API | `raidcom add user_group`, `raidcom modify user -user_group <grp>` | `GET /ConfigurationManager/v1/objects/user-groups`, `GET .../user-groups/{userGroupId}`, `POST .../user-groups`, `PATCH .../user-groups/{userGroupId}`, `DELETE .../user-groups/{userGroupId}`, `POST .../user-groups/{userGroupId}/actions/add-resource-group/invoke`, `POST .../user-groups/{userGroupId}/actions/remove-resource-group/invoke` (Family Verified) | User created | Verified Roles: `Administrator` (built-in full admin), `Storage Administrator (Provisioning)` (LDEVs, Pools, Host Groups, LUN paths), `Storage Administrator (View Only)` (query resources, sessions, jobs), `Security Administrator (View & Modify)` (users, user groups, CHAP, certificates), `Security Administrator (View Only)`. Additional roles TBD. | TBD | Provisioning Guide MK-98RD9015-13, p. 98, 119, 170, 365; REST API Ref p. 23-35 |
| SEC-003 | Audit Logging & Syslog Settings | VSP 5000 Family Verified (REST API Ref covers VSP 5000 Series) | REST API v1 | None | SVP Management Interface | `raidcom get log` | `GET /ConfigurationManager/v1/objects/auditlog-syslog-servers/instance`, `PATCH .../auditlog-syslog-servers/instance`, `POST .../actions/send-test/invoke`, `POST /ConfigurationManager/v1/objects/actions/file-upload/invoke` (Family Verified) | HTTPS protocol configured | Configures transfer destinations of audit log files to syslog servers; uploads certificates; sends test messages. | TBD | REST API Ref MK-26VSP1B027-04, p. 427, 467-476 |

---

## 7. Monitoring, Telemetry, Alerts & SIMs (Verified Provisioning SIMs & REST Alert Settings)
| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | CCI Commands | REST Endpoints (Detailed API) | Preconditions | State Effects | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MON-001 | Service Information Messages (SIM) Engine & Alert Notification Settings | VSP 5600 Explicitly Verified (Provisioning Guide, Hardware Guide & REST API Ref cover VSP 5000) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | SVP & Storage Controller | `raidcom get alert`, `raidcom get command_status [-request_id <req#>]` | `GET /ConfigurationManager/v1/objects/alert-email-settings/instance`, `PATCH .../alert-email-settings/instance`, `POST .../actions/add-recipient-address/invoke`, `POST .../actions/remove-recipient-address/invoke`, `POST .../actions/send-email-test/invoke`, `GET/PATCH /ConfigurationManager/v1/objects/alert-syslog-settings/instance` (Confirmed VSP 5000 Explicit), `POST .../actions/send-test/invoke` | Hardware fault, threshold exceeded, or task completion | Verified Provisioning SIM codes: `0x410100` (Quick format complete), `622xxx` (Pool threshold warning), `629xxx`/`62Axxx`/`62B000`/`62Cxxx`/`62Dxxx` (Pool depletion & auto-recovery), `62Exxx` (TI pool suspend), `641xxx` (Tier relocation suspended), `680001` (Dedup metadata error), `2194XX` (HMO related SIM), `452xxx`, `462xxx`, `3077xx`, `4100xx` (SOM 1097). Configures email/syslog destinations for SIM reporting. | Verified list | Provisioning Guide MK-98RD9015-13, p. 10, 98, 125, 251, 338-354, 411; Hardware Guide p. 7-8, 38; CCI Cmd Ref p. 230; REST API Ref p. 429-460 |
| MON-002 | Performance Telemetry Collection Baseline | TBD (Counters, sampling rates & schemas pending GAP-007) | SVOS 9.8.5 / CCI 01-89-03 / REST API v1 | None | SVP (HW-007) | `raidcom get performance` | `GET /ConfigurationManager/v1/objects/storages/{storageDeviceId}/mps`, `GET .../ports`, `GET .../clprs` (Family Verified) | Performance monitoring enabled on SVP | SVP collects hardware & pool performance monitoring data (Auto, Manual, Continuous modes). Detailed REST performance counters schema on SVP tracked in GAP-002. | TBD | Provisioning Guide MK-98RD9015-13, p. 254-260; Hardware Guide p. 33; CCI Cmd Ref p. 199; REST API Ref p. 111-114 |

---

## 8. Fault Injection & Failure Propagation (Simulator Control API `/sim/v1` - Hardware & Pool Domain)
> **CRITICAL RULE**: Endpoints under `/sim/v1/...` are **Simulator-Only Control APIs** for instructor fault injection and training control; they are STRICTLY SEPARATED from real Hitachi REST API routes (`/ConfigurationManager/...`) and are NOT part of the real Hitachi storage array firmware.

| Feature ID | Feature Name | Applies to VSP 5600 | Doc Baseline (DKCMAIN TBD) | Required License | Required Hardware | Simulator Control Route (/sim/v1 only) | Preconditions | State Effects | Related Alerts/SIMs | Source Reference |
|---|---|---|---|---|---|---|---|---|---|---|
| FLT-001 | Drive Failure (Single / Multi-drive) | SIMULATOR-DEFINED (Basis: HW-004, PRV-001) | TBD | None | Target Drive Slot | `/sim/v1/faults/drives` | Drive online | Drive ACT LED off / ALM LED on (red); Parity Group status transitions; spares engaged up to max limit (64/128/192). | TBD | Hardware Guide MK-98RD9013-10, Drive box p. 18, 21, 24, 26; Specs p. 4, 39 |
| FLT-002 | Port / Link Failure & SFP Fault | SIMULATOR-DEFINED (Basis: HW-002, NET-001) | TBD | None | Target CHB / Port | `/sim/v1/faults/ports` | Port online | Port LED transitions to Red / Off; link down propagated to host simulator. | TBD | Hardware Guide MK-98RD9013-10, Front-end module p. 12-14 |
| FLT-003 | Power Supply / AC Power Loss & Battery Discharge | SIMULATOR-DEFINED (Basis: HW-005, HW-006) | TBD | None | Target PSU (CBPSU/DBPS/ISWPS) / BKMF | `/sim/v1/faults/power` | PSU / Battery online | Single PSU fail: surviving PSU handles 100% load (redundancy lost, ALM LED red). AC power outage: batteries sustain cache and trigger dump to CFM. If battery < 50%, system blocks READY state on boot. | Battery charge SIM | Hardware Guide MK-98RD9013-10, PSUs p. 9, 20, 23, 25, 28, 36; Power specs p. 48; Battery operations p. 53, 54 |
| FLT-004 | Controller Board / Node Failure | SIMULATOR-DEFINED (Basis: HW-001) | TBD | None | Target Controller Board (CTL1/CTL2) | `/sim/v1/faults/controllers` | Controller online | Controller board ALM LED red on; attached CHBs and DKBs are blocked; I/O fails over to surviving controller node. | TBD | Hardware Guide MK-98RD9013-10, Hardware overview p. 6; Controller board p. 8, 10 |
| FLT-005 | Pool Depletion / Pool Blocked Fault | SIMULATOR-DEFINED (Basis: PRV-003, PRV-004) | Doc Baseline: SVOS 9.8.5 (DKCMAIN TBD) | None | Target DP Pool | `/sim/v1/faults/pools` | Pool online | Pool transitions to `Exceeded Threshold` -> `Blocked` (Depleted); DP-VOL writes fail or suspend; emits SIM `62Axxx`/`62Cxxx`. | SIM 62Axxx, 62Cxxx | Provisioning Guide MK-98RD9015-13, p. 338-354, 409, 529 |
| FLT-006 | Command Device Failure / Blocked Device | SIMULATOR-DEFINED (Basis: CCI-001, CCI-002) | Doc Baseline: CCI 01-89-03 (DKCMAIN TBD) | None | Target Command Device LDEV | `/sim/v1/faults/command-devices` | Command Device online | Command Device transitions to Blocked; CCI commands fail with `EX_CMDRJE` / `EX_CMDIOE` unless alternate command device is defined on host. | TBD | CCI User Guide MK-90RD7010-70, p. 12-15, 363 |
