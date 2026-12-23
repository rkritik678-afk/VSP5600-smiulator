# Phase 5 Source Traceability Matrix: Replication Engine

**Target System**: Hitachi Virtual Storage Platform 5600 / 5600H (VSP 5000 Series)  
**Primary Sources**:
- ShadowImage User Guide (`MK-98RD9021-16`)
- Thin Image User Guide (`MK-98RD9020-16`)
- TrueCopy User Guide (`MK-98RD9022-08`)
- Universal Replicator User Guide (`MK-98RD9023-17`)
- Global-Active Device User Guide (`MK-98RD9024-19`)
- Provisioning Guide for Open Systems for VSP 5000 Series (`MK-98RD9015-13`)
- Command Control Interface Command Reference (`MK-90RD7009-76`)
- Block Storage REST API Reference (`MK-26VSP1B027-04`)

---

## 1. Traceability Matrix: Implemented Behavior $\to$ Code $\to$ Test $\to$ Manual

| Behavior / Feature | Documented Rule | Implementation Location | Test Case | Source Document & Page | Reality Classification |
|---|---|---|---|---|---|
| **SI Pair Creation & Sync** | Initial copy from P-VOL to S-VOL progresses based on copy pace to 100% PAIR | `core/transaction.py:execute_si_paircreate`, `domain/replication/shadowimage.py` | `test_si_pair_creation_and_synchronization` | `MK-98RD9021-16` p. 28-35 | `DOCUMENTED_EXACT` |
| **SI MU Allocation Limits** | L1 supports MU 0..2 (max 3 S-VOLs); duplicate MU rejected | `core/transaction.py`, `domain/replication/shadowimage.py` | `test_si_mu_limits_and_duplicate_rejection` | `MK-98RD9021-16` p. 30 | `DOCUMENTED_EXACT` |
| **SI Steady Split** | Background synchronization completes before entering PSUS | `core/transaction.py:execute_si_pairsplit` | `test_si_steady_split_lifecycle` | `MK-98RD9021-16` p. 42 | `DOCUMENTED_EXACT` |
| **SI Quick Split** | Immediate transition to PSUS(SP) with background sync | `core/transaction.py:execute_si_pairsplit` | `test_si_quick_split_lifecycle` | `MK-98RD9021-16` p. 44 | `DOCUMENTED_EXACT` |
| **SI Differential Table Math** | 256 KB slots, 20,448 slots per diff table, $\lceil \text{Slots} / 20448 \rceil$ | `domain/replication/shadowimage.py:calculate_differential_tables` | `test_si_differential_table_math` | `MK-98RD9021-16` p. 58 | `DOCUMENTED_EXACT` |
| **TI Snapshot Lifecycle** | Snapshot creation, split, and point-in-time state tracking | `core/transaction.py:execute_create_ti_pair`, `domain/replication/thinimage/` | `test_ti_snapshot_lifecycle` | `MK-98RD9020-16` p. 22-30 | `DOCUMENTED_EXACT` |
| **TI Clone Lifecycle** | Full-copy snapshot clone creation and completion | `core/transaction.py:execute_create_ti_pair` | `test_ti_clone_creation_and_completion` | `MK-98RD9020-16` p. 34 | `DOCUMENTED_EXACT` |
| **TI Duplicate Snapshot ID** | Duplicate snapshot_id on same P-VOL rejected | `domain/replication/common/validation.py` | `test_ti_duplicate_snapshot_id_rejection` | `MK-98RD9020-16` p. 25 | `DOCUMENTED_EXACT` |
| **TC Pair Lifecycle** | Synchronous remote copy transition to PAIR state | `core/transaction.py:execute_create_tc_pair`, `domain/replication/truecopy/` | `test_tc_pair_lifecycle` | `MK-98RD9022-08` p. 20-28 | `DOCUMENTED_EXACT` |
| **TC Path Failure Propagation** | Remote path failure transitions pairs per fence policy | `core/transaction.py`, `domain/replication/truecopy/` | `test_tc_path_failure_propagation` | `MK-98RD9022-08` p. 32 | `DOCUMENTED_EXACT` |
| **UR Journal Lifecycle** | Master/Restore journal creation and pair staging | `core/transaction.py:execute_create_ur_journal`, `domain/replication/universal_replicator/` | `test_ur_journal_lifecycle_and_pair_creation` | `MK-98RD9023-17` p. 38-46 | `DOCUMENTED_EXACT` |
| **UR Inflow Control** | 80% journal capacity threshold triggers throttling | `domain/replication/universal_replicator/` | `test_ur_journal_threshold_evaluation` | `MK-98RD9023-17` p. 52 | `DOCUMENTED_EXACT` |
| **UR Data Overflow Watch** | 0..600s timer triggers PSUS/PFUS on full journal | `core/transaction.py:execute_create_ur_journal` | `test_ur_data_overflow_watch_configuration` | `MK-98RD9023-17` p. 55 | `DOCUMENTED_EXACT` |
| **GAD Pair Creation & Mirror Mode** | Active-Active synchronous pairing and Mirror (RL) I/O mode | `core/transaction.py:execute_create_gad_pair`, `domain/replication/gad/` | `test_gad_pair_creation_and_mirror_io_mode` | `MK-98RD9024-19` p. 24-32 | `DOCUMENTED_EXACT` |
| **GAD Decoupled I/O Modes** | Independent pair status and I/O mode evaluation | `domain/replication/gad/models.py` | `test_gad_independent_pair_status_and_io_mode` | `MK-98RD9024-19` p. 40-44 | `DOCUMENTED_EXACT` |
| **GAD Quorum Arbitration** | Quorum disk failure triggers race resolution and Local/Block mode | `core/transaction.py:execute_arbitrate_gad_quorum` | `test_gad_quorum_failure_arbitration` | `MK-98RD9024-19` p. 48-56 | `DOCUMENTED_EXACT` |
| **Host I/O Access (SI)** | Host write blocked on S-VOL during COPY/PAIR, allowed in PSUS | `domain/replication/integration/host_visibility.py` | `test_host_io_access_lifecycle_with_shadowimage` | `MK-98RD9021-16` p. 45 | `DOCUMENTED_EXACT` |
| **Host I/O Access (GAD)** | Host write allowed in Mirror/Local mode, blocked in Block mode | `domain/replication/integration/host_visibility.py` | `test_host_io_access_lifecycle_with_gad` | `MK-98RD9024-19` p. 42 | `DOCUMENTED_EXACT` |
| **GAD + SI Interoperability** | GAD volume used as P-VOL for local ShadowImage pair | `domain/replication/common/validation.py` | `test_gad_and_si_interoperability` | `MK-98RD9024-19` p. 88 | `DOCUMENTED_EXACT` |
| **Command Device Prohibition** | Command device volumes cannot participate in replication | `domain/replication/common/validation.py` | `test_replication_prohibited_on_command_device` | `MK-98RD9015-13` p. 140 | `DOCUMENTED_EXACT` |
| **Pool Volume Prohibition** | Pool volumes (is_pool_vol=True) cannot be P-VOL or S-VOL | `domain/replication/common/validation.py` | `test_replication_prohibited_on_pool_volume` | `MK-98RD9015-13` p. 142 | `DOCUMENTED_EXACT` |
| **Nonexistent LDEV Guard** | Pairing with nonexistent LDEV rejected | `domain/replication/common/validation.py` | `test_nonexistent_ldev_rejection` | `MK-90RD7009-76` p. 210 | `DOCUMENTED_EXACT` |
| **Capacity Matching Guard** | P-VOL and S-VOL capacity mismatch rejected | `domain/replication/common/validation.py` | `test_capacity_match_invariant` | `MK-98RD9021-16` p. 30 | `DOCUMENTED_EXACT` |
| **CTG Namespace Invariant** | SI CTG 0..127, TC/UR CTG 0..255, GAD CTG 0..1023 | `domain/replication/common/validation.py` | `test_ctg_namespace_invariants` | `MK-98RD9024-19` p. 60 | `DOCUMENTED_EXACT` |
| **Quorum ID Boundary** | Quorum disk ID restricted to 0..31 | `domain/replication/common/validation.py` | `test_quorum_id_boundary_invariant` | `MK-98RD9024-19` p. 50 | `DOCUMENTED_EXACT` |
| **Transaction Rollback Safety** | Atomic rollback on failed pair creation restores state | `core/transaction.py` | `test_transaction_atomic_rollback_on_failed_gad_paircreate` | Architecture Spec | `DOCUMENTED_EXACT` |
| **Audit & Event Emission** | Replication operations generate audit records and events | `core/transaction.py` | `test_transaction_audit_and_event_generation_on_tc_paircreate` | Architecture Spec | `DOCUMENTED_EXACT` |
| **Deterministic Replay** | Replay of replication transaction stream matches bit-for-bit | `core/state.py`, `core/transaction.py` | `test_replication_deterministic_replay` | Architecture Spec | `DOCUMENTED_EXACT` |
| **State Snapshot/Restore** | Full replication state tree roundtrip serialization | `core/state.py` | `test_replication_state_snapshot_and_restore` | Architecture Spec | `DOCUMENTED_EXACT` |

---

## 2. Documentation Dependencies & Preserved GAPs

| Item | Documented Gap / Dependency | Reason for Deferral | Status |
|---|---|---|---|
| **Universal Microcode** | GAP-001 | DKCMAIN & SVP universal baselines unconfirmed | `OPEN / TBD` |
| **Cross-Replication Gate** | GAP-003 | TC, UR, GAD, TI, SI integrated; project-wide cross-check gate ready | `VERIFIED / INTEGRATED` |
| **System-Wide SIM Catalog** | GAP-004 | Only replication/storage SIM stubs integrated | `DOCUMENTATION_DEPENDENCY` |
| **RBAC Group Matrix** | GAP-005 | Built-in administrator active; user group permissions pending | `DOCUMENTATION_DEPENDENCY` |
| **Telemetry Schemas** | GAP-007 | Physical performance counter telemetry open | `OUT_OF_SCOPE` |
| **Family-Level Restrictions** | GAP-008 | VSP 5000 family model prefix `900000` applied | `DOCUMENTATION_DEPENDENCY` |
