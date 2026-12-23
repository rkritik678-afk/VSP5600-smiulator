# Pinned Documentation / Software Baseline

- **Array Family / Model**: Hitachi Virtual Storage Platform 5000 Series (VSP 5600 / VSP 5600H)

## 1. Approved Documentation Set

| Document Title | Document Number | Version Label | Last Updated (Recorded) | Release Relative to Others | Risk Note |
|---|---|---|---|---|---|
| Virtual Storage Platform 5000 Series Hardware Guide | MK-98RD9013-10 | 90-09-2x (Rev 10) | 2025-10-07 | Hardware baseline | Covers VSP 5000 series hardware components. Exact microcode statement on p. 2 specifies 90-09-2x. |
| Provisioning Guide for Open Systems for VSP 5000 Series | MK-98RD9015-13 | SVOS 9.8.5 (Rev 13) | 2023-10-30 | Intermediate SVOS release | Publication date recorded as 2023-10-30; covers provisioning, pools, LDEVs, host modes. |
| Command Control Interface User and Reference Guide | MK-90RD7010-70 | CCI 01-83-03 | 2025-09-02 | Older CCI release | Syntax and daemon lifecycle may differ slightly from 01-89-03. |
| Virtual Storage Platform Family CCI Command Reference | MK-90RD7009-76 | CCI 01-89-03 | 2026-09-02 | Newer CCI release | Family-level command reference; primary syntax reference. |
| Virtual Storage Platform Block Storage REST API Reference | MK-26VSP1B027-04 | A3-05-4x / A0-05-4x (SVOS RF 9.8.7) | 2026-09-29 | Newest SVOS reference | Detailed API requires prerequisite firmware 90-09-32 or later (p. 2). |
| Hitachi TrueCopy® User Guide | MK-98RD9022-08 | SVOS 9.6.0 (Rev 08) | 2023-10-30 | Oldest SVOS reference | Publication date 2023-10-30; replication behavior may predate later 9.8.x features. |
| Universal Replicator User Guide | MK-98RD9023-17 | SVOS 9.8.6 (Rev 17) | 2023-10-30 | Newer SVOS reference | Publication date 2023-10-30 (PDF generated 2026-10-07); covers UR async replication & journals. |
| Hitachi Thin Image User Guide | MK-98RD9020-16 | SVOS 9.8.6 (Rev 16) | 2023-10-30 | Intermediate SVOS reference | Publication date 2023-10-30; covers Thin Image snapshot/clone replication & pools. |
| Global Active Device User Guide | MK-98RD9024-19 | SVOS 9.8.7 (Rev 19) | 2025-10-30 | Latest SVOS reference | Publication date 2025-10-30 (PDF generated 2026-10-07); covers GAD active-active replication & Quorum Disk. |

## 2. Firmware and Software Baseline Status

- **DKCMAIN Microcode Baseline**: **TBD** (Universal baseline remains unconfirmed; individual feature prerequisites are verified per feature).
- **SVP Firmware Baseline**: **TBD** (Not confirmed by any approved source document).
- **SVOS Reference Baselines**:
  - `9.8.5` (Provisioning Guide MK-98RD9015-13)
  - `9.6.0` (TrueCopy User Guide MK-98RD9022-08)
  - `9.8.6` (Universal Replicator User Guide MK-98RD9023-17)
  - `9.8.7` (Global Active Device User Guide MK-98RD9024-19)
  - `SVOS RF 9.8.7` (REST API Reference MK-26VSP1B027-04)
- **CCI Reference Baseline**: `01-89-03` (Source: MK-90RD7009-76) / `01-83-03` (Source: MK-90RD7010-70)
- **REST API Reference Baseline**: `v1` / `1.55.0` (Source: MK-26VSP1B027-04, p. 19; Detailed API only)

---

## 3. Pending User Approval Proposals (ADDENDUM 01)

### 3.1 Proposed CCI Conflict Rule [PROPOSED, NEEDS APPROVAL]
> *Proposal*: For command syntax, options, and output formats, the CCI Command Reference (`01-89-03`) is authoritative. For architecture, HORCM lifecycle, command-device behavior, and authentication, the CCI User Guide (`01-83-03`) is authoritative. Where the two disagree on any item, log a GAP naming both pages, implement nothing for that item until the user decides, and record the decision here.
> *Status*: **AWAITING USER APPROVAL**.

### 3.2 Proposed Provisional Simulator Baseline [PROPOSED, NEEDS APPROVAL]
> *Proposal*: Define `SIM-BASELINE-PROVISIONAL`:
> - What it is: A simulator design decision, NOT a statement about real VSP 5600 array firmware.
> - Proposed value: DKCMAIN `90-09-32` (the REST Detailed API prerequisite, REST API Reference p. 2).
> - Effect: Features whose documented prerequisite is higher than this value are gated off by default and can be enabled per scenario by an instructor.
> - Review trigger: Replace with real baseline when release notes or model-specific firmware source is approved (GAP-001).
> *Status*: **AWAITING USER APPROVAL** (Universal baseline remains `TBD` in simulator engine).

- **ShadowImage Feature-Specific Firmware Prerequisites (MK-98RD9021-16)**:
  - DP-VOL capacity expansion while maintaining pair status: `90-04-04-00/00 or later` on VSP 5000 Series (p. 89).
  - *Note: Universal DKCMAIN / SVP microcode baselines remain TBD per GAP-001.*
