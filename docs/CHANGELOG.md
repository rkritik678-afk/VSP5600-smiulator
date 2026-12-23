# Documentation Changelog: Hitachi VSP 5600 Simulator

All changes to the documentation set (`CAPABILITY_MATRIX.md`, `GAPS.md`, `SOURCES.md`, `VERSION.md`, `SPOTCHECK_01.md`, and `/docs/inventory/`) are recorded here by date and stage.

---

## ADDENDUM 01 (2026-10-07)

- **CAPABILITY_MATRIX.md**:
  - Section 1: Approval status updated to `DRAFT. Approval is recorded in the Approval Record below.`
  - Section 1: Added `Approval Record` and `Approval Conditions` block with placeholders for user approval and explicit conditions `COND-001`, `COND-002`, `COND-003`.
  - Section 2: Replaced 4-class applicability scheme with strict 5-class system: `EXPLICIT-5600`, `FAMILY-5000`, `CONDITIONAL`, `SIMULATOR-DEFINED`, `TBD`.
  - Section 2: Re-evaluated and updated specific row labels:
    * `MON-002` (Performance telemetry): re-labeled `TBD` (telemetry counters/schemas tracked in GAP-007).
    * `SEC-002` (RBAC): re-labeled `FAMILY-5000` (partial: 5 verified roles in GAP-005, rest TBD).
    * `FLT-001` to `FLT-006` (Fault injection): re-labeled `SIMULATOR-DEFINED` with documented basis links.
    * `REP-003` (TrueCopy): re-labeled `FAMILY-5000` (evidence page naming 5600: `none found`).
  - Section 3: Added `Inventory Coverage Summary` table at top of matrix tracking CCI commands and REST endpoints.
  - Section 4: Added TrueCopy `State Glossary` table in Section 5.1 (`SMPL`, `COPY`, `PAIR`, `PSUS`, `SSUS`, `PSUE`, `SSWS`, `Suspending`, `Deleting`, `HOLD`).
  - Section 5: Appended Section 5.2 covering Universal Replicator (UR) state engine, journal architecture, RIO pull mechanics, 13-transition matrix, and error codes (`MK-98RD9023-17`).

- **Inventories (`/docs/inventory/`)**:
  - Created `/docs/inventory/cci_commands.csv` (17 rows covering TrueCopy and Universal Replicator commands, syntax, valid states, documented errors, and citations).
  - Created `/docs/inventory/rest_endpoints.csv` (18 rows covering TrueCopy and Universal Replicator Detailed REST API endpoints, schemas, async job polling, error codes, and citations).

- **SOURCES.md**:
  - Added Universal Replicator User Guide `MK-98RD9023-17` (SVOS 9.8.6, Rev 17 / Publication date: 2023-10-30; Generated: 2026-10-07).
  - Added `SSUS` to the TrueCopy state list in row 6.

- **VERSION.md**:
  - Section 1: Added complete documentation-set table comparing document revisions, release sequence, and risk notes.
  - Section 2: Documented SVOS reference versions (9.8.5, 9.6.0, 9.8.6, RF 9.8.7) and confirmed DKCMAIN/SVP baselines remain `TBD`.
  - Section 3: Documented Section 5.3 (Proposed CCI Guide Conflict Rule) and Section 5.4 (Proposed `SIM-BASELINE-PROVISIONAL` DKCMAIN 90-09-32) as `[PROPOSED, NEEDS APPROVAL]`.

- **GAPS.md**:
  - GAP-002 (REST Telemetry): Marked superseded and merged into GAP-007.
  - GAP-003 (Replication): Updated to mark TrueCopy and Universal Replicator as **VERIFIED**; GAD, SI, and TI remain open.
  - GAP-007 (Performance Telemetry): Appended note incorporating REST telemetry counter schemas from GAP-002.
  - Added GAP-009: CCI User Guide (01-83-03) vs Command Reference (01-89-03) version differences.
  - Added GAP-010: TrueCopy Guide SVOS 9.6.0 vs later SVOS 9.8.x references.
  - Added GAP-011: Hardware Guide (MK-98RD9013-10) microcode coverage wording.
  - Added GAP-012: Simulator Baseline (`SIM-BASELINE-PROVISIONAL`) pending user decision.

- **SPOTCHECK_01.md**:
  - Created `/docs/SPOTCHECK_01.md` recording spot-check audit of all 20 SSB error codes, numerical limits, REST parameters, and CCI options with 100% match against source documentation.

---

## ADDENDUM 02 (2026-10-08)

- **Phase 5 Replication Engine Completion**:
  - Implemented and verified all 5 replication technologies (ShadowImage, Thin Image, TrueCopy, Universal Replicator, Global-Active Device) on top of the Phase 2 Canonical State Engine, Phase 3 Core Storage & Hardware Engine, and Phase 4 Connectivity & Host Engine.
  - Created [PHASE5_REPLICATION_ARCHITECTURE.md](file:///e:/VSP5600/docs/architecture/PHASE5_REPLICATION_ARCHITECTURE.md) documenting unified replication store, pair lifecycles, CTG boundaries, differential math, and lock hierarchy.
  - Created [PHASE5_TRACEABILITY.md](file:///e:/VSP5600/docs/verification/PHASE5_TRACEABILITY.md) mapping all 29 Phase 5 replication test cases to official Hitachi documentation and code locations.
  - Created [PHASE5_FINAL_VERIFICATION_REPORT.md](file:///e:/VSP5600/docs/verification/PHASE5_FINAL_VERIFICATION_REPORT.md) confirming 173/173 tests passing (100% pass rate).

