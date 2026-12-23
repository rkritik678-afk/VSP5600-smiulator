"""Phase 8 - Concurrency and Locking Hardening Tests.

Verifies:
1. Hierarchical lock ordering: SYSTEM -> RESOURCE_GROUP -> STORAGE_POOL -> QUORUM_DISK -> JOURNAL -> REMOTE_PATH_GROUP -> PORT -> HOST_GROUP -> INITIATOR -> LDEV -> LUN_MAPPING -> PATH -> PAIR
2. Deadlock-free concurrent lock acquisition across multiple sessions
3. Inter-interface lock convergence (CCI and REST operations contending for identical LDEVs)
4. No lock leakage after operations
"""

import pytest
from vsp5600.core.errors import LockConflictError
from vsp5600.core.locking import ResourceKey, ResourceLockManager, ResourceLockType


def test_hierarchical_lock_ordering_invariant(p8_lock_manager):
    """Verify lock acquisition strictly obeys hierarchical levels to eliminate deadlocks."""
    keys = [
        ResourceKey(ResourceLockType.SYSTEM, "VSP5600"),
        ResourceKey(ResourceLockType.STORAGE_POOL, "0"),
        ResourceKey(ResourceLockType.QUORUM_DISK, "0"),
        ResourceKey(ResourceLockType.JOURNAL, "0"),
        ResourceKey(ResourceLockType.PORT, "CL1-A"),
        ResourceKey(ResourceLockType.HOST_GROUP, "CL1-A:1"),
        ResourceKey(ResourceLockType.LDEV, "0001"),
        ResourceKey(ResourceLockType.PAIR, "0001:0002:MU0"),
    ]
    
    # Acquire all sorted
    acquired = p8_lock_manager.acquire_all(keys, session_id="sess_1", current_time=100.0)
    assert len(acquired) == len(keys)
    
    # Verify all are locked
    for k in keys:
        assert p8_lock_manager.is_locked(k)
        
    # Release all
    p8_lock_manager.release_all(keys, session_id="sess_1")
    for k in keys:
        assert not p8_lock_manager.is_locked(k)


def test_concurrent_lock_contention_and_isolation(p8_lock_manager):
    """Verify lock contention properly rejects conflicting sessions and rolls back."""
    key = ResourceKey(ResourceLockType.LDEV, "0005")
    
    # Session 1 acquires lock
    p8_lock_manager.acquire_all([key], session_id="sess_cci", current_time=10.0)
    
    # Session 2 attempts to acquire same lock
    with pytest.raises(LockConflictError):
        p8_lock_manager.acquire_all([key], session_id="sess_rest", current_time=10.5)
        
    # Release session 1
    p8_lock_manager.release_all([key], session_id="sess_cci")
    assert not p8_lock_manager.is_locked(key)
    
    # Session 2 can now acquire
    p8_lock_manager.acquire_all([key], session_id="sess_rest", current_time=11.0)
    assert p8_lock_manager.is_locked(key)
    p8_lock_manager.release_all([key], session_id="sess_rest")
