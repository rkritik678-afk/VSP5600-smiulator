# Phase 4 Connectivity & Host Engine Architecture

**Target Platform**: Hitachi Virtual Storage Platform 5600 / VSP 5600H (VSP 5000 Series)  
**Layer**: Front-End Connectivity, Host Group Management, Initiator Registration, LUN Mapping, Host Environment, Multipath Discovery

---

## 1. Architectural Overview

Phase 4 builds the authoritative **Connectivity & Host Engine** on top of the Canonical State Engine (Phase 2) and Core Storage Engine (Phase 3). It establishes the end-to-end I/O connectivity pipeline:

```
[Host System] ── (HBA WWPN / IQN) 
       │
       ▼
[Front-End CHB Port] (CL1-A, CL1-B, CL2-A, CL2-B)
       │
       ▼
[Host Group] (0..254 per Port, Host Mode, Host Mode Options)
       │
       ▼
[LUN Mapping] (LUN 0..2047 ──► LDEV 0x0000..0xFFFF)
       │
       ▼
[Core Storage LDEV] (Basic Parity Group VOL or DP-VOL)
```

---

## 2. Component Structure

### 2.1 Front-End Ports (`FrontEndPort`)
- **Protocols Supported**: Fibre Channel (`FC` 32Gbps / 16Gbps / 8Gbps / 4Gbps / Auto), `iSCSI` (10GbE / 25GbE), `NVMe-oF` (FC-NVMe).
- **Default Port Configuration**: 4 high-speed 32G FC Ports (`CL1-A`, `CL1-B`, `CL2-A`, `CL2-B`) distributed across Controller Chassis nodes with ALUA enabled.
- **Port Operational States**: `NORMAL`, `BLOCKED`, `FAILED`, `UNINSTALLED`.

### 2.2 Host Groups (`HostGroup`)
- **Port Capacity**: Up to 255 Host Groups per port (`0..254`). Default HG 0 (`1HG` / default) automatically provisioned on every active port.
- **Host Modes**: 11 verified OS target modes (`00` Standard, `01` Solaris, `03` AIX, `05` Tru64, `07` HP-UX, `09` Linux, `0A` OpenVMS, `0C` VMware ESXi, `0F` Windows, `21` Hyper-V, `2C` Linux NVMe-oF).
- **Host Mode Options (HMOs)**: 19 verified documented options with per-mode compatibility matrices (e.g., HMO 54 REPORT LUNS, HMO 63 VAAI XCOPY, HMO 68 ALUA Explicit, HMO 73 UNMAP, HMO 114 Fast Failover).

### 2.3 Initiator Registration (`HostInitiator`)
- **WWN / IQN Normalization**: Automatic canonical formatting of 16-hex WWPNs (stripping colons, hyphens, periods, uppercase conversion) and RFC 3720 IQNs.
- **Registration Constraints**: Uniqueness within host group, validation of host association, dynamic login tracking.

### 2.4 LUN Mapping Subsystem (`LunMapping`)
- **Strict Independence of LUN ID and LDEV ID**: LUN ID (`0..2047`) and LDEV ID (`0x0000..0xFFFF`) are completely dissociated.
- **Validation Guards**:
  - Rejection of duplicate LUN IDs within the same Host Group.
  - Rejection of mapping the same LDEV to multiple LUN IDs within the same Host Group.
  - Verification that the target LDEV exists and is in a valid state in `state.storage.ldevs`.

### 2.5 Host Visibility & Multi-path Discovery Engine (`HostVisibilityEngine`)
- **Host Simulation**: Represents host compute nodes (`HostEnvironment`) with registered HBA initiators.
- **Path Enumeration**: Derives all active and standby logical paths across ports and host groups matching host initiators.
- **Aggregate Multipath Health Derivation**:
  - `FULLY_AVAILABLE`: All candidate paths active and ports operational.
  - `DEGRADED`: At least one active path operational while others are blocked/failed.
  - `UNAVAILABLE`: Zero functional paths available to the storage device.

---

## 3. Concurrency, Locking, and Transaction Integration

Phase 4 operations integrate directly into the authoritative 17-stage Transaction Engine with granular hierarchical locking:

$$\text{PORT (5A)} \to \text{HOST\_GROUP (5B)} \to \text{INITIATOR (5C)} \to \text{LDEV (6)} \to \text{LUN\_MAPPING (6A)} \to \text{PATH (6B)}$$

- **Atomic Transactions**: All mutations execute with lock acquisition, state cloning, rollback protection, event emission (`HOST_GROUP_CREATED`, `INITIATOR_REGISTERED`, `LUN_MAPPED`, `PORT_STATE_CHANGED`), and audit journal entry creation.
- **Cross-Interface Parity**: Mutations originating from CCI adapter, REST API adapter, or Simulation Fault Injection converge on the identical canonical state tree.
