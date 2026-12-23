# Authoritative Resource Lock Hierarchy & Deadlock Prevention

**Project**: Hitachi Virtual Storage Platform 5600 / VSP 5600H Deep Behavioral Backend Simulator  
**Module**: `vsp5600.core.locking.ResourceLockManager`  
**Status**: AUTHORITATIVE & DETERMINISTIC  

---

## 1. Global Lock Hierarchy

To guarantee deadlock-free concurrency across all mutating interfaces (CCI, REST, Simulation Harness), every transaction must acquire resource locks in strictly increasing order according to the global hierarchy below:

```
[Level 1]  SYSTEM
   ↓
[Level 2]  RESOURCE_GROUP
   ↓
[Level 3]  STORAGE_POOL
   ↓
[Level 4]  QUORUM_DISK
   ↓
[Level 4A] JOURNAL
   ↓
[Level 5]  REMOTE_PATH_GROUP
   ↓
[Level 5A] PORT
   ↓
[Level 5B] HOST_GROUP
   ↓
[Level 5C] INITIATOR
   ↓
[Level 6]  LDEV
   ↓
[Level 6A] LUN_MAPPING
   ↓
[Level 6B] PATH
   ↓
[Level 7]  PAIR
```

---

## 2. Hierarchy Implementation & Subsystem Mapping

In `vsp5600.core.locking.ResourceLockType`, lock targets are tagged with sortable prefixes:

| Enum Name | Enum Value | Subsystem Scope | Typical Operation |
| :--- | :--- | :--- | :--- |
| `SYSTEM` | `1_SYSTEM` | Global Subsystem | Array-level maintenance, firmware simulation |
| `RESOURCE_GROUP` | `2_RESOURCE_GROUP` | Multi-Tenancy / VSM | Virtual storage machine allocation |
| `STORAGE_POOL` | `3_STORAGE_POOL` | Pool Subsystem | Pool creation, expansion, depletion threshold edit |
| `QUORUM_DISK` | `4_QUORUM_DISK` | GAD Replication | Quorum registration, response timeout adjustment |
| `JOURNAL` | `4A_JOURNAL` | UR Replication | Master/Restore journal creation, overflow watch config |
| `REMOTE_PATH_GROUP`| `5_REMOTE_PATH_GROUP`| Remote Connectivity | Remote path add, RIO MIH / Blocked Path config |
| `PORT` | `5A_PORT` | Front-End Connectivity| Port attribute modify, speed/topology change |
| `HOST_GROUP` | `5B_HOST_GROUP` | Host Visibility | Host group add, Host Mode / HMO configuration |
| `INITIATOR` | `5C_INITIATOR` | Host Connectivity | WWN / iSCSI Initiator registration |
| `LDEV` | `6_LDEV` | Core Storage / Volumes | LDEV format, capacity allocation, label update |
| `LUN_MAPPING` | `6A_LUN_MAPPING` | LUN Pathing | LUN ID mapping to LDEV |
| `PATH` | `6B_PATH` | Host I/O Pathing | Alternate path assignment |
| `PAIR` | `7_PAIR` | Replication Store | Paircreate, pairsplit, pairresync, pairdelete |

---

## 3. Subsystem-Specific Logical Ordering

Subsystem-specific workflows (such as replication pair management or host connectivity provisioning) operate on subsets of this global hierarchy while maintaining total order:

1. **Replication Subset**:
   `QUORUM_DISK` (4) / `JOURNAL` (4A) → `REMOTE_PATH_GROUP` (5) → `LDEV` (6) → `PAIR` (7)
2. **Host Visibility Subset**:
   `PORT` (5A) → `HOST_GROUP` (5B) → `INITIATOR` (5C) → `LDEV` (6) → `LUN_MAPPING` (6A)
3. **Storage Substrate Subset**:
   `RESOURCE_GROUP` (2) → `STORAGE_POOL` (3) → `LDEV` (6)

---

## 4. Deadlock Prevention & Acquisition Rules

1. **Automatic Lexicographical & Hierarchical Sorting**:
   When a transaction requests multiple locks via `ResourceLockManager.acquire_all(keys, session_id, current_time)`, the keys are sorted first by `lock_type.value` and second by `resource_id`.
2. **Atomic All-or-Nothing Acquisition**:
   If any lock in the requested set is held by another session, all locks acquired up to that point in the current request are immediately rolled back and a `LockConflictError` is raised.
3. **RAID Context Scoping**:
   Transactions utilize the `hold_locks` context manager to ensure locks are guaranteed to release upon completion or error (Stage 16).

---

## 5. Verification References

- `tests/phase2/test_transaction_engine.py`: Tests lock release upon completion and failure.
- `tests/test_shadowimage_vertical_slice.py`: Tests lock conflicts and concurrency.
- `tests/phase8/test_concurrency_stress.py`: Verifies hierarchical lock ordering and multithreaded contention.
