# Phase 4 Source Traceability Matrix: Connectivity & Host Engine

**Target System**: Hitachi Virtual Storage Platform 5600 / 5600H (VSP 5000 Series)  
**Primary Sources**:
- Provisioning Guide for Open Systems for VSP 5000 Series (`MK-98RD9015-13`)
- Hitachi Virtual Storage Platform 5000 Series Hardware Guide (`MK-98RD9013-10`)
- Block Storage REST API Reference (`MK-26VSP1B027-04`)
- Command Control Interface Command Reference (`MK-90RD7009-76`)

---

## 1. Traceability Matrix: Implemented Behavior $\to$ Code $\to$ Test $\to$ Manual

| Behavior / Feature | Documented Rule | Implementation Location | Test Case | Source Document & Page | Reality Classification |
|---|---|---|---|---|---|
| **Port Protocols** | FC 32G/16G/8G/4G/Auto, iSCSI 10G/25G, NVMe-oF | `domain/connectivity/models.py` | `test_default_ports_initialization`, `test_fc_port_speed_validation` | `MK-98RD9013-10` p. 30 | `DOCUMENTED_EXACT` |
| **Port State Mutation** | Fault control supports NORMAL, BLOCKED, FAILED | `core/transaction.py:execute_set_port_state` | `test_port_state_mutation_via_transaction` | `MK-98RD9013-10` p. 34 | `DOCUMENTED_EXACT` |
| **Host Group Capacity** | 0..254 (Max 255 Host Groups per port) | `domain/connectivity/validation.py` | `test_host_group_id_out_of_range_rejection` | `MK-98RD9015-13` p. 111 | `DOCUMENTED_EXACT` |
| **Duplicate HG Guard** | Duplicate HG ID on same port rejected | `domain/connectivity/validation.py` | `test_create_duplicate_host_group_rejection` | `MK-98RD9015-13` p. 111 | `DOCUMENTED_EXACT` |
| **HG Deletion Guard** | Deleting HG with registered WWNs or LUNs rejected | `core/transaction.py:execute_delete_host_group` | `test_delete_host_group_with_initiators_or_mappings_rejection` | `MK-98RD9015-13` p. 114 | `DOCUMENTED_EXACT` |
| **WWN Normalization** | 16-hex formatting across colon/hyphen/raw formats | `domain/connectivity/validation.py` | `test_wwn_normalization`, `test_wwn_normalization_invariant` | `MK-98RD9015-13` p. 115 | `DOCUMENTED_EXACT` |
| **Invalid WWN Rejection**| Malformed or short WWNs rejected | `domain/connectivity/validation.py` | `test_invalid_wwn_rejection` | `MK-98RD9015-13` p. 115 | `DOCUMENTED_EXACT` |
| **Initiator Registration**| Register / deregister initiator lifecycle | `core/transaction.py:execute_register_initiator` | `test_initiator_registration_lifecycle` | `MK-98RD9015-13` p. 115 | `DOCUMENTED_EXACT` |
| **Host Modes Catalog** | 11 verified OS host modes (`00`, `01`, `03`, `05`, `07`, `09`, `0A`, `0C`, `0F`, `21`, `2C`) | `domain/connectivity/host_modes.py` | `test_documented_host_modes_catalog` | `MK-98RD9015-13` p. 118-125 | `DOCUMENTED_EXACT` |
| **Invalid Host Mode** | Undocumented host mode codes rejected | `domain/connectivity/host_modes.py` | `test_invalid_host_mode_rejection` | `MK-98RD9015-13` p. 118 | `DOCUMENTED_EXACT` |
| **Host Mode Options** | 19 verified HMOs with compatibility matrix | `domain/connectivity/host_modes.py` | `test_documented_hmo_catalog`, `test_invalid_hmo_rejection` | `MK-98RD9015-13` p. 126-138 | `DOCUMENTED_EXACT` |
| **HMO Configuration** | Enable/disable HMOs via TransactionEngine | `core/transaction.py:execute_set_host_mode_option` | `test_set_hmo_transaction` | `MK-98RD9015-13` p. 126 | `DOCUMENTED_EXACT` |
| **LUN ≠ LDEV Separation**| LUN ID (0..2047) independent of LDEV ID | `core/transaction.py:execute_add_lun_mapping` | `test_lun_mapping_distinguishes_lun_and_ldev_id` | `MK-98RD9015-13` p. 112 | `DOCUMENTED_EXACT` |
| **Duplicate LUN Guard** | Mapping already used LUN in same HG rejected | `domain/connectivity/validation.py` | `test_duplicate_lun_id_rejection` | `MK-98RD9015-13` p. 112 | `DOCUMENTED_EXACT` |
| **Duplicate LDEV Guard**| Mapping same LDEV twice in same HG rejected | `domain/connectivity/validation.py` | `test_duplicate_ldev_in_same_hg_rejection` | `MK-98RD9015-13` p. 112 | `DOCUMENTED_EXACT` |
| **Nonexistent LDEV Guard**| Mapping nonexistent LDEV rejected | `domain/connectivity/validation.py` | `test_nonexistent_ldev_mapping_rejection` | `MK-98RD9015-13` p. 112 | `DOCUMENTED_EXACT` |
| **LUN Unmapping** | Remove LUN mapping and update host visibility | `core/transaction.py:execute_delete_lun_mapping` | `test_unmapping_lun_success`, `test_host_discovery_unmapped_lun_removed` | `MK-98RD9015-13` p. 113 | `DOCUMENTED_EXACT` |
| **Host Device Discovery**| Compute node discovers devices via matching WWNs | `domain/host/simulator.py` | `test_host_discovery_single_lun_mapped` | `MK-98RD9015-13` p. 110 | `DOCUMENTED_EXACT` |
| **Multipath Aggregate** | FULLY_AVAILABLE, DEGRADED, UNAVAILABLE | `domain/host/simulator.py` | `test_multipath_dual_path_fully_available`, `test_multipath_degraded_on_single_port_failure`, `test_multipath_unavailable_on_all_ports_failure` | `MK-98RD9015-13` p. 110 | `DOCUMENTED_EXACT` |
| **Deterministic Replay**| Replay of connectivity operations produces bit-for-bit match | `core/transaction.py`, `core/state.py` | `test_connectivity_deterministic_replay` | Architecture Spec | `DOCUMENTED_EXACT` |
| **State Snapshot/Restore**| Full serialization and restore fidelity for connectivity/host | `core/state.py` | `test_connectivity_state_snapshot_and_restore` | Architecture Spec | `DOCUMENTED_EXACT` |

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
