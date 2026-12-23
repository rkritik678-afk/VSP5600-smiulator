# ShadowImage (SI) Source Traceability Matrix

**Target System**: Hitachi Virtual Storage Platform 5600 / 5600H (VSP 5000 Series)  
**Verification Level**: Phase 2 Finalization  
**Primary Source**: Hitachi ShadowImage User Guide (`MK-98RD9021-16`) & CCI Command Reference (`MK-90RD7009-76`)  
**Status**: 100% SOURCE TRACEABLE FOR IMPLEMENTED FEATURES

---

## 1. Traceability Matrix: Implemented Behavior $\to$ Code $\to$ Test $\to$ Manual

| Item / Feature | Documented Behavior | Implementation Location | Test Case | Source Document & Page | Reality Category |
|---|---|---|---|---|---|
| **MU 0..2 (L1)** | Max 3 L1 S-VOLs per P-VOL; MU numbers 0, 1, 2 | `domain/replication/shadowimage.py:ShadowImageEngine` | `test_mu_valid_range_0_1_2` | `MK-98RD9021-16` p. 9 | `DOCUMENTED_EXACT` |
| **Invalid MU Rejection** | MU numbers <0 or >2 rejected | `domain/replication/shadowimage.py:validate_paircreate` | `test_mu_invalid_negative`, `test_mu_invalid_above_max` | `MK-98RD9021-16` p. 9, 99 | `DOCUMENTED_EXACT` |
| **Duplicate MU** | Reusing MU on same P-VOL emits SSB `2E31`/`205B` | `domain/replication/shadowimage.py:validate_paircreate` | `test_ssb_205b_mu_in_use`, `test_shadowimage_ssb_duplicate_mu` | `MK-98RD9021-16` p. 99 | `DOCUMENTED_EXACT` |
| **Max 3 L1 S-VOLs** | 4th S-VOL on P-VOL rejected with SSB `2E31`/`2326` | `domain/replication/shadowimage.py:validate_paircreate` | `test_mu_max_l1_svols_limit` | `MK-98RD9021-16` p. 104 | `DOCUMENTED_EXACT` |
| **Same LDEV Pairing** | P-VOL and S-VOL cannot be same LDEV (SSB `2E31`/`2331`) | `domain/replication/shadowimage.py:validate_paircreate` | `test_pvol_svol_same_ldev_rejection` | `MK-98RD9021-16` p. 105 | `DOCUMENTED_EXACT` |
| **Capacity Mismatch** | Mismatched volume capacity rejected (SSB `2E31`/`2331`) | `domain/replication/shadowimage.py:validate_paircreate` | `test_capacity_mismatch_rejection`, `test_shadowimage_ssb_capacity_mismatch` | `MK-98RD9021-16` p. 105 | `DOCUMENTED_EXACT` |
| **Emulation Mismatch** | Mismatched volume emulation rejected (SSB `2E31`/`2331`) | `domain/replication/shadowimage.py:validate_paircreate` | `test_emulation_mismatch_rejection` | `MK-98RD9021-16` p. 105 | `DOCUMENTED_EXACT` |
| **S-VOL Single Role** | S-VOL already paired rejected with SSB `2E31`/`205B` | `domain/replication/shadowimage.py:validate_paircreate` | `test_svol_already_paired_rejection` | `MK-98RD9021-16` p. 99 | `DOCUMENTED_EXACT` |
| **CTG ID Range** | CTG IDs must be `0..127` (SSB `2E31`/`2310`) | `domain/replication/shadowimage.py:validate_paircreate` | `test_ctg_id_out_of_range` | `MK-98RD9021-16` p. 10 | `DOCUMENTED_EXACT` |
| **Copy Pace 1..15** | Copy pace must be within 1..15 | `domain/replication/shadowimage.py:validate_paircreate` | `test_copy_pace_range_validation` | `MK-98RD9021-16` p. 15 | `DOCUMENTED_EXACT` |
| **Initial Copy Progress** | `SMPL` $\to$ `COPY(PD)` $\to$ `COPY` $\to$ `PAIR` | `core/transaction.py:execute_si_paircreate` | `test_standard_initial_copy_progression` | `MK-98RD9021-16` p. 76-78 | `DOCUMENTED_EXACT` |
| **Immediate Split** | `paircreate -split` transitions to `PSUS` | `core/transaction.py:execute_si_paircreate` | `test_immediate_split_paircreate` | `MK-98RD9021-16` p. 110 | `DOCUMENTED_EXACT` |
| **Steady Split** | `PAIR` $\to$ `COPY(SP)` $\to$ `PSUS` (S-VOL blocked during copy) | `core/transaction.py:execute_si_pairsplit` | `test_steady_split_lifecycle` | `MK-98RD9021-16` p. 77, 110 | `DOCUMENTED_EXACT` |
| **Quick Split** | `PAIR` $\to$ `PSUS(SP)` (instant S-VOL R/W) $\to$ `PSUS` | `core/transaction.py:execute_si_pairsplit` | `test_quick_split_lifecycle` | `MK-98RD9021-16` p. 77, 110 | `DOCUMENTED_EXACT` |
| **Forward Resync** | `PSUS` $\to$ `COPY(RS)` $\to$ `PAIR` | `core/transaction.py:execute_si_pairresync` | `test_resync_and_delete_lifecycle` | `MK-98RD9021-16` p. 77, 110 | `DOCUMENTED_EXACT` |
| **Delete Pair** | `pairsplit -S` deletes pair $\to$ `SMPL` | `core/transaction.py:execute_si_pairdelete` | `test_resync_and_delete_lifecycle` | `MK-98RD9021-16` p. 76, 110 | `DOCUMENTED_EXACT` |
| **Delete In PSUS(SP)** | Delete rejected during Quick Split copy (SSB `2E31`/`23EF`) | `domain/replication/shadowimage.py:validate_pairdelete` | `test_ssb_23ef_delete_during_quick_split` | `MK-98RD9021-16` p. 109 | `DOCUMENTED_EXACT` |
| **Diff Tables Formula** | $\lceil(\text{Cap\_KB}/256)/20448\rceil$ slots | `domain/replication/shadowimage.py:calculate_differential_tables` | `test_diff_tables_formula_10gb`, `test_diff_tables_formula_1tb` | `MK-98RD9021-16` p. 12-13 | `DOCUMENTED_EXACT` |
| **Copy Progression Rate** | Copy rate proportional to pace; simulator models as $\text{pace} \times 10\text{ MB/s}$ | `core/transaction.py:execute_si_paircreate` | `test_standard_initial_copy_progression` | `MK-98RD9021-16` p. 15 (pace priority) | `SIMULATOR_APPROXIMATION` |
| **Split & Resync Timers** | Steady split (10s), Quick split (5s), Resync (5s) background durations | `core/transaction.py` | `test_steady_split_lifecycle`, `test_quick_split_lifecycle`, `test_resync_and_delete_lifecycle` | Hardware load dependent | `SIMULATOR_APPROXIMATION` |
| **CCI Columnar Output** | `pairdisplay -fc` format (simplified column subset) | `adapters/cci/formatter.py` | `test_cci_adapter_commands` | `MK-90RD7009-76` p. 176 | `DOCUMENTED_EXACT` |
| **REST Local Copy Pairs** | `/v1/objects/storages/{sid}/local-copypairs` | `adapters/rest/app.py` | `test_dual_interface_full_lifecycle_convergence` | `MK-26VSP1B027-04` p. 110 | `DOCUMENTED_EXACT` |

---

## 2. Documentation Dependencies & Deferred Items

| Item | Documented Gap / Dependency | Reason for Deferral | Status |
|---|---|---|---|
| **Universal Microcode** | GAP-001 | DKCMAIN & SVP universal baselines unconfirmed; feature prerequisites isolated | `DOCUMENTATION_DEPENDENCY` |
| **Cross-Replication Gate** | GAP-003 | TC, UR, GAD, TI integration verified in doc reports; engine implementation deferred to later phases | `DEFERRED` |
| **System-Wide SIM Catalog** | GAP-004 | Only replication-specific SIMs verified; full system catalog pending | `DOCUMENTATION_DEPENDENCY` |
| **RBAC Group Matrix** | GAP-005 | Only basic storage administrator verified | `DOCUMENTATION_DEPENDENCY` |
| **Telemetry Schemas** | GAP-007 | Telemetry counter schemas open | `OUT_OF_SCOPE` |
| **Family-Level Restrictions** | GAP-008 | VSP 5000 family model prefix `900000` applied; detailed per-endpoint restrictions tracked | `DOCUMENTATION_DEPENDENCY` |
