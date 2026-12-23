# Phase 3 Source Traceability Matrix: Core Storage & Hardware Engine

**Target System**: Hitachi Virtual Storage Platform 5600 / 5600H (VSP 5000 Series)  
**Primary Sources**:
- Hitachi Virtual Storage Platform 5000 Series Hardware Guide (`MK-98RD9013-10`)
- Provisioning Guide for Open Systems for VSP 5000 Series (`MK-98RD9015-13`)
- Block Storage REST API Reference (`MK-26VSP1B027-04`)
- Command Control Interface Command Reference (`MK-90RD7009-76`)

---

## 1. Traceability Matrix: Implemented Behavior $\to$ Code $\to$ Test $\to$ Manual

| Behavior / Feature | Documented Rule | Implementation Location | Test Case | Source Document & Page | Reality Classification |
|---|---|---|---|---|---|
| **Node Scaling** | 2 to 8 nodes / 1 to 4 node-pairs supported | `domain/hardware/capabilities.py` | `test_node_pair_scaling_limits` | `MK-98RD9013-10` p. 18 | `DOCUMENTED_EXACT` |
| **Cache Memory Range** | 256 GB min, up to 12,288 GB (12 TB) max | `domain/hardware/capabilities.py` | `test_cache_limits_boundaries` | `MK-98RD9013-10` p. 20 | `DOCUMENTED_EXACT` |
| **Shared Memory Range** | 64 GB min, up to 1,024 GB (1 TB) max | `domain/hardware/capabilities.py` | `test_cache_limits_boundaries` | `MK-98RD9013-10` p. 20 | `DOCUMENTED_EXACT` |
| **Drive Enclosures** | NBX (24), FBX (12), SBX (24), UBX (60) | `domain/hardware/capabilities.py` | `test_drive_box_slot_capacities` | `MK-98RD9013-10` p. 24 | `DOCUMENTED_EXACT` |
| **Model Drive Support** | VSP 5600: NVMe/SAS SSD/FMD; 5600H: +SAS HDD | `domain/hardware/capabilities.py` | `test_model_drive_support_matrix` | `MK-98RD9013-10` p. 22 | `DOCUMENTED_EXACT` |
| **RAID6 Layouts** | `6D+2P` (8 drives), `14D+2P` (16 drives) | `domain/storage/capacity.py` | `test_raid6_layouts_capacity_calculation` | `MK-98RD9015-13` p. 44 | `DOCUMENTED_EXACT` |
| **RAID5 Layouts** | `3D+1P` (4 drives), `7D+1P` (8 drives) | `domain/storage/capacity.py` | `test_raid5_layouts_capacity_calculation` | `MK-98RD9015-13` p. 44 | `DOCUMENTED_EXACT` |
| **RAID1 Layouts** | `2D+2D` (4 drives), `4D+4D` (8 drives) | `domain/storage/capacity.py` | `test_raid1_layouts_capacity_calculation` | `MK-98RD9015-13` p. 44 | `DOCUMENTED_EXACT` |
| **PG Drive Homogeneity**| Mixed families or drive capacities rejected | `domain/storage/dependencies.py` | `test_drive_to_parity_group_dependency_validation` | `MK-98RD9015-13` p. 48 | `DOCUMENTED_EXACT` |
| **PG Deletion Guard** | PG deletion blocked if active LDEVs bound | `domain/storage/dependencies.py` | `test_parity_group_deletion_with_bound_ldevs_rejection` | `MK-98RD9015-13` p. 49 | `DOCUMENTED_EXACT` |
| **Pool ID Range** | Pool IDs `0..127` (Max 128 pools) | `core/transaction.py:execute_create_pool` | `test_storage_pool_id_limit_validation` | `MK-98RD9015-13` p. 82 | `DOCUMENTED_EXACT` |
| **Pool Deletion Guard** | Pool deletion blocked if active DP-VOLs bound | `domain/storage/dependencies.py` | `test_storage_pool_deletion_with_bound_dp_vols_rejection` | `MK-98RD9015-13` p. 88 | `DOCUMENTED_EXACT` |
| **Pool-VOL Expansion** | Formatted Basic LDEVs expand pool capacity | `core/transaction.py:execute_expand_pool` | `test_pool_expansion_with_formatted_ldev` | `MK-98RD9015-13` p. 84 | `DOCUMENTED_EXACT` |
| **Pool-VOL Restrictions**| Unformatted or DP-VOL LDEVs rejected as Pool-VOL| `domain/storage/dependencies.py` | `test_pool_expansion_unformatted_ldev_rejection`, `test_pool_expansion_dp_vol_rejection` | `MK-98RD9015-13` p. 84 | `DOCUMENTED_EXACT` |
| **LDEV ID Limits** | `0x0000..0xFFFF` (0..65535); Max 65,280 volumes | `core/transaction.py:execute_create_ldev` | `test_ldev_id_boundary_limits` | `MK-98RD9015-13` p. 74 | `DOCUMENTED_EXACT` |
| **LDEV Capacity Bounds** | Min 48 KB (1 track / 96 blocks); Max 256 TB | `domain/storage/capacity.py` | `test_ldev_capacity_minimum_boundary`, `test_ldev_capacity_maximum_boundary` | `MK-98RD9015-13` p. 75 | `DOCUMENTED_EXACT` |
| **Quick Format Usability**| Instant `QIN` usable state with background format| `core/transaction.py:execute_format_ldev` | `test_quick_format_lifecycle_progression` | `MK-98RD9015-13` p. 78 | `DOCUMENTED_EXACT` |
| **Normal Format Blocker**| `FMT` state blocks volume until completion | `core/transaction.py:execute_format_ldev` | `test_normal_format_lifecycle_progression` | `MK-98RD9015-13` p. 78 | `DOCUMENTED_EXACT` |
| **Resource Group Range** | IDs `0..1023` (Max 1,024 Resource Groups) | `core/transaction.py:execute_create_resource_group` | `test_resource_group_limit_validation` | `MK-98RD9015-13` p. 140 | `DOCUMENTED_EXACT` |
| **meta_resource Guard** | Deleting Resource Group 0 (`meta_resource`) rejected| `domain/storage/dependencies.py` | `test_meta_resource_deletion_rejection` | `MK-98RD9015-13` p. 141 | `DOCUMENTED_EXACT` |
| **RG Deletion Guard** | RG deletion blocked if assigned resources exist | `domain/storage/dependencies.py` | `test_resource_group_deletion_with_assigned_resources_rejection` | `MK-98RD9015-13` p. 141 | `DOCUMENTED_EXACT` |
| **VSM Virtualization** | Virtual serial number and model mapping | `core/transaction.py:execute_create_vsm` | `test_vsm_creation_and_resource_group_mapping` | `MK-98RD9024-19` p. 22 | `DOCUMENTED_EXACT` |
| **Quick Format Timing** | 5.0s background zeroing duration in simulation | `core/transaction.py` | `test_quick_format_lifecycle_progression` | Simulation Clock | `SIMULATOR_APPROXIMATION` |
| **Normal Format Timing**| 15.0s background formatting duration in simulation | `core/transaction.py` | `test_normal_format_lifecycle_progression` | Simulation Clock | `SIMULATOR_APPROXIMATION` |

---

## 2. Documentation Dependencies & Open GAPs

| Item | Documented Gap / Dependency | Reason for Deferral | Status |
|---|---|---|---|
| **Universal Microcode** | GAP-001 | DKCMAIN & SVP universal baselines unconfirmed | `OPEN / TBD` |
| **Cross-Replication Gate** | GAP-003 | TC, UR, GAD, TI engines deferred to Phase 5 | `OPEN / DEFERRED` |
| **System-Wide SIM Catalog** | GAP-004 | Only replication/storage SIM stubs integrated | `DOCUMENTATION_DEPENDENCY` |
| **RBAC Group Matrix** | GAP-005 | Built-in administrator active; user group permissions pending | `DOCUMENTATION_DEPENDENCY` |
| **Telemetry Schemas** | GAP-007 | Physical performance counter telemetry open | `OUT_OF_SCOPE` |
| **Family-Level Restrictions** | GAP-008 | VSP 5000 family model prefix `900000` applied | `DOCUMENTATION_DEPENDENCY` |
