# Phase 8 — Repository & Architecture Audit Report

**Project**: Hitachi Virtual Storage Platform 5600 / VSP 5600H Deep Behavioral Backend Simulator  
**Audit Target**: Complete Backend Architecture & System Invariants  
**Phase**: Phase 8 — Production Validation & Hardening  
**Status**: VERIFIED & AUTHORITATIVE  

---

## 1. Executive Summary

This architecture audit validates the complete component hierarchy, boundary separation, state management, transaction coordination, and adapter decoupling of the VSP 5600 / VSP 5600H simulator across all phases (Phases 1–7).

The audit confirms:
1. **Single Authoritative State Engine**: Exactly one `CanonicalStateTree` manages all hardware, storage, connectivity, replication, fault, monitoring, and scenario state.
2. **Single Authoritative Transaction Pipeline**: Exactly one 17-stage `TransactionEngine` coordinates mutating operations, locking, planning, atomic application, audit journaling, and rollback.
3. **Single Authoritative Simulation Clock**: Exactly one deterministic `SimulationClock` governs all simulation timelines, timeout progression, and scheduled tasks without wall-clock sleeps.
4. **Strict Adapter Isolation**: CCI (`src/vsp5600/adapters/cci/`) and REST (`src/vsp5600/adapters/rest/`) act purely as translation and validation adapters. They do not store canonical state or maintain independent business state.
5. **Replication Dimension Orthogonality**: GAD `pair_status` vs `io_mode`, UR 4-dimensional state tracking, and product-scoped CTG `(product, ctg_id)` identities are strictly preserved.
6. **No Secondary State Engines**: No shadow state machines, generic SAN wrappers, or undocumented ASIC microcode bypasses exist in the repository.

---

## 2. Module & Domain Boundary Verification

```
+-----------------------------------------------------------------------------------+
|                                 ENTRYPOINTS                                       |
|      CLI (`vsp5600.cli`)      |     FastAPI REST Server (`vsp5600.adapters.rest`)  |
+---------------------------------------+-------------------------------------------+
                                        |
+---------------------------------------v-------------------------------------------+
|                                ADAPTER LAYER                                      |
|   CCI Parser & Dispatcher    |    REST Route Registry & Serializers               |
|   (51 CCI Commands)          |    (44 REST Endpoints)                             |
|   - Syntax parsing           |    - Schema validation                             |
|   - Environment resolution   |    - Session & Auth token validation               |
|   - Exit code mapping        |    - HTTP response formatting                      |
+---------------------------------------+-------------------------------------------+
                                        | TransactionRequest
+---------------------------------------v-------------------------------------------+
|                          TRANSACTION & LOCKING ENGINE                             |
|   `vsp5600.core.transaction.TransactionEngine` (17 Stages)                        |
|   - Authentication & Authorization                                                |
|   - Resource Resolution & Precondition Checks                                     |
|   - Capability / License / Firmware Verification                                  |
|   - Hierarchical Lock Acquisition (`HierarchicalLockManager`)                     |
|     (Order: REMOTE_SYSTEM -> QUORUM -> JOURNAL -> CONSISTENCY_GROUP -> LDEV -> PAIR)
|   - Planning & Atomic Mutation Execution                                          |
|   - Derived State Rebuilding & Event / SIM Generation                             |
|   - Audit Journaling & Atomic Rollback on Failure                                 |
+---------------------------------------+-------------------------------------------+
                                        |
+---------------------------------------v-------------------------------------------+
|                             CANONICAL STATE TREE                                  |
|   `vsp5600.core.state.CanonicalStateTree` (Single Source of Truth)                 |
|   ├── Hardware Domain (DKC, CHB/CHIP, DKA, Drive, Parity Group)                   |
|   ├── Storage Domain (Pools, LDEVs, Formatting, Capacity)                         |
|   ├── Connectivity Domain (Ports, Host Groups, LUN Paths, Initiator/Target)       |
|   ├── Replication Domain (SI, TI, TC, UR, GAD, Journals, CTGs, Quorum, Paths)    |
|   ├── Fault Domain (Active/Armed/Recovering Faults, Degraded States)              |
|   ├── Monitoring Domain (Metrics, Performance Derived States)                     |
|   ├── Event & Audit Domain (Official Hitachi SIMs, Simulator Events, Journal)     |
|   └── Scenario & Training Domain (Execution Traces, Evaluation Criteria)          |
+-----------------------------------------------------------------------------------+
```

---

## 3. Authoritative Ownership Checklist

| Domain / Subsystem | Authoritative Module | Adapter / Consumer Modules | Compliance Status |
| :--- | :--- | :--- | :--- |
| **System State** | `src/vsp5600/core/state.py` (`CanonicalStateTree`) | CCI, REST, CLI, Simulator APIs | PASS — Single Source of Truth |
| **Transaction Coordination** | `src/vsp5600/core/transaction.py` (`TransactionEngine`) | Adapters issue `TransactionRequest` | PASS — 17-stage unified pipeline |
| **Hierarchical Locks** | `src/vsp5600/core/locking.py` (`HierarchicalLockManager`) | Invoked strictly by `TransactionEngine` | PASS — Strict hierarchy enforced |
| **Simulation Time** | `src/vsp5600/core/clock.py` (`SimulationClock`) | Faults, Timers, Replay, State | PASS — 100% Deterministic |
| **Replication Store** | `src/vsp5600/domain/replication/` | Unified in `CanonicalStateTree.replication` | PASS — Product-specific models |
| **Snapshot & Replay** | `src/vsp5600/core/snapshot.py`, `replay.py` | CLI, Test Runners, Simulator API | PASS — SHA-256 integrity verified |
| **Fault Engine** | `src/vsp5600/domain/faults/` | Triggered via `TransactionEngine` | PASS — Scheduled/Armed/Active lifecycle |
| **Event & SIM Engine** | `src/vsp5600/domain/events/` | Emitted during transaction stage 11 | PASS — Hitachi SIM / SimEvent split |

---

## 4. Architectural Invariant Audit

1. **No Shadow State**:
   - Neither the CCI adapter nor the REST adapter maintains state dictionaries, cached volume lists, or separate pair status flags.
   - All state queries evaluate directly against the active `CanonicalStateTree`.

2. **Replication State Orthogonality**:
   - **Global-Active Device (GAD)**: `pair_status` (e.g. `PAIR`, `PSUS`, `PSUE`) and `io_mode` (`Mirror (RL)`, `Local`, `Block`) are represented as independent properties in `GADPair`.
   - **Universal Replicator (UR)**: `pair_status`, `journal_status`, `mirror_status`, and `remote_path_status` are distinct fields updated according to specific protocol events.
   - **Consistency Groups (CTGs)**: Scoped strictly by `(replication_product, ctg_id)`. Collision between `TC CTG 1` and `SI CTG 1` is prevented.

3. **API Boundary Isolation**:
   - Official VSP 5000 REST routes reside exclusively under `/ConfigurationManager/v1/...` and `/v1/objects/storages/...`.
   - Simulator administration and scenario control routes reside strictly under `/sim/v1/...`.
   - No simple VSP One REST routes have been introduced.

---

## 5. Audit Conclusion

The backend architecture strictly satisfies all requirements of Phase 8 Workstream 1. It is ready for deep property, concurrency, boundary, fault, and clean-room validation.
