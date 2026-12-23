# Phase 3 Architecture: Core Storage & Hardware Engine

**Target System**: Hitachi Virtual Storage Platform 5600 / 5600H (VSP 5000 Series)  
**Status**: Production Substrate Implemented & Verified  
**Primary Sources**:
- Hitachi Virtual Storage Platform 5000 Series Hardware Guide (`MK-98RD9013-10`)
- Provisioning Guide for Open Systems for VSP 5000 Series (`MK-98RD9015-13`)

---

## 1. Scope and Objective
Phase 3 establishes the authoritative Core Storage & Hardware Engine for the VSP 5600/5600H behavioral training simulator on top of the Phase 2 Canonical State Engine. This substrate provides the necessary physical inventory, topology, RAID parity groups, storage pools, pool-VOLs, LDEVs, capacity validation, resource groups, VSM virtualization, and dependency graph required by future connectivity (Phase 4), replication (Phase 5), and CLI/REST surfaces (Phase 6).

---

## 2. Hardware Domain Model
The hardware domain (`src/vsp5600/domain/hardware/`) models only documented physical hardware entities from `MK-98RD9013-10`:

```
┌──────────────────────────────────────────────────────────────────┐
│                      Controller Chassis (R-DKC)                  │
│  - Cache Memory: 256 GB to 12,288 GB (12 TB)                     │
│  - Shared Memory: 64 GB to 1,024 GB (1 TB)                       │
│  - Dual Redundant Power & Cooling                                │
├────────────────────────────────┬─────────────────────────────────┤
│          Node Pair 0           │           Node Pair 1           │
│  ├── Node 0 (16 MP cores)      │   ├── Node 2 (16 MP cores)      │
│  └── Node 1 (16 MP cores)      │   └── Node 3 (16 MP cores)      │
└────────────────────────────────┴─────────────────────────────────┘
                                 │
                                 ▼ (DKBN / Interconnect)
┌──────────────────────────────────────────────────────────────────┐
│                       Drive Enclosures                           │
│  ├── NBX-00: 24 × NVMe SSDs (Slots 0..23, Slots 22..23 Spares)   │
│  └── NBX-01: 24 × NVMe SSDs (Slots 0..23, Slots 22..23 Spares)   │
└──────────────────────────────────────────────────────────────────┘
```

- **Supported Drive Enclosures**:
  - `NBX`: 2U 24-slot direct-attach NVMe Drive Box
  - `FBX`: 2U 12-slot Flash Module Drive (FMD) Box
  - `SBX`: 2U 24-slot 2.5-inch Small Form Factor SAS Box
  - `UBX`: 4U 60-slot 3.5-inch Large Form Factor SAS High-Density Box

---

## 3. Storage Hierarchy & Dependency Graph

Referential integrity and structural rules are strictly enforced through `StorageDependencyGraph`:

$$\text{Physical Drives} \longrightarrow \text{Parity Group} \longrightarrow \text{Pool-VOL} \longrightarrow \text{Storage Pool} \longrightarrow \text{LDEV} \longrightarrow \text{Resource Group} \longrightarrow \text{VSM}$$

### Dependency Constraints:
1. **Drive Isolation**: A physical drive belongs to at most one Parity Group. Designated spare drives cannot form Parity Groups.
2. **Homogeneity**: Drives forming a Parity Group must have identical family types and capacity sizes.
3. **Parity Group Deletion Protection**: Cannot delete a Parity Group if active LDEVs or Pool-VOLs remain bound.
4. **Pool Deletion Protection**: Cannot delete a Storage Pool if active DP-VOLs remain bound.
5. **Pool-VOL Requirements**: Only formatted Basic LDEVs can be assigned as Pool-VOLs (DP-VOLs are rejected).
6. **Resource Group Access Boundaries**: Deleting a Resource Group is prohibited if assigned resources exist. `meta_resource` (RG 0) can never be deleted.

---

## 4. Supported RAID Layouts & Capacity Formulation

Documented RAID layouts from `MK-98RD9015-13` p. 44 are validated with exact usable capacity formulas:

| RAID Level | Layout | Total Drives | Data Drives | Parity / Mirror Drives | Usable Capacity Formula |
|---|---|---|---|---|---|
| **RAID6** | `6D+2P` | 8 | 6 | 2 | $6 \times \text{Drive\_Capacity}$ |
| **RAID6** | `14D+2P`| 16 | 14 | 2 | $14 \times \text{Drive\_Capacity}$ |
| **RAID5** | `3D+1P` | 4 | 3 | 1 | $3 \times \text{Drive\_Capacity}$ |
| **RAID5** | `7D+1P` | 8 | 7 | 1 | $7 \times \text{Drive\_Capacity}$ |
| **RAID1** | `2D+2D` | 4 | 2 | 2 | $2 \times \text{Drive\_Capacity}$ |
| **RAID1** | `4D+4D` | 8 | 4 | 4 | $4 \times \text{Drive\_Capacity}$ |

---

## 5. Storage Pools & LDEV Substrate

### Dynamic Provisioning (HDP) Pools:
- **Pool IDs**: `0..127` (Max 128 pools).
- **Thresholds**: User-configurable warning (`warning_threshold_pct`) and depletion thresholds.
- **Expansion**: Adding formatted Pool-VOLs immediately increments `total_capacity_bytes`.

### Logical Devices (LDEVs):
- **LDEV IDs**: `0x0000` to `0xFFFF` (`0..65535`), with documented system maximum of 65,280 volumes.
- **Emulation**: `OPEN-V` standard open-systems emulation.
- **Block Alignment**: 512-byte block size; 48 KB (1 track / 96 blocks) minimum volume size; 256 TB maximum volume size.
- **Formatting States**:
  - `NML`: Normal formatted and usable.
  - `UNF`: Unformatted.
  - `FMT`: Normal background formatting (volume blocked during format).
  - `QIN`: Quick formatting (volume instantly formatted and usable, background zeroing scheduled via deterministic clock).
  - `BLK`: Blocked / Blockade.

---

## 6. Resource Groups & VSM Virtualization

### Resource Groups:
- **Range**: `0..1023` (Max 1,024 Resource Groups).
- **Default**: Resource Group 0 (`meta_resource`) owns all unassigned resources.
- **Protection**: RG 0 is protected against deletion. Non-zero RGs require zero assigned resources before deletion.

### Virtual Storage Machine (VSM):
- **Range**: `0..63` VSM instances.
- **Attributes**: `virtual_serial_number`, `virtual_model` ("VSP 5600"), `resource_group_ids`, and virtual-to-real LDEV ID translation table.

---

## 7. Transaction Integration & Concurrency

All mutating Phase 3 operations flow strictly through `TransactionEngine` and acquire sorted hierarchical locks via `ResourceLockManager`:

$$\text{SYSTEM (0)} \to \text{RESOURCE\_GROUP (1)} \to \text{STORAGE\_POOL (2)} \to \text{QUORUM\_DISK (3)} \to \text{REMOTE\_PATH\_GROUP (4)} \to \text{LDEV (5)} \to \text{PAIR (6)}$$

Mutations are atomic: if any validation step fails, locks are released immediately and no partial state is applied.
