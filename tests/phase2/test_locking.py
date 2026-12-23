"""Centralized Resource Locking & Concurrency Tests."""

import pytest
from vsp5600.core.errors import LockConflictError
from vsp5600.core.locking import (
    ResourceKey,
    ResourceLockManager,
    ResourceLockType,
)


def test_lock_hierarchical_sorting():
    """Verifies that ResourceKey sorts strictly by hierarchy type then resource ID."""
    k_pair = ResourceKey(ResourceLockType.PAIR, "0001:0002:MU0")
    k_ldev1 = ResourceKey(ResourceLockType.LDEV, "0001")
    k_ldev2 = ResourceKey(ResourceLockType.LDEV, "0002")
    k_pool = ResourceKey(ResourceLockType.STORAGE_POOL, "0")
    k_sys = ResourceKey(ResourceLockType.SYSTEM, "900001")

    unordered = [k_pair, k_ldev2, k_sys, k_pool, k_ldev1]
    sorted_keys = sorted(unordered)

    # Expected order: SYSTEM -> POOL -> LDEV 0001 -> LDEV 0002 -> PAIR
    assert sorted_keys == [k_sys, k_pool, k_ldev1, k_ldev2, k_pair]


def test_lock_conflict_and_atomic_rollback():
    """Verifies that when an acquisition fails midway, all already acquired locks are rolled back."""
    mgr = ResourceLockManager()

    k1 = ResourceKey(ResourceLockType.LDEV, "0001")
    k2 = ResourceKey(ResourceLockType.LDEV, "0002")

    # Session 1 acquires k2
    mgr.acquire_all([k2], session_id="sess_1", current_time=100.0)

    # Session 2 attempts to acquire [k1, k2] -> k1 succeeds, k2 fails -> k1 must be released!
    with pytest.raises(LockConflictError):
        mgr.acquire_all([k1, k2], session_id="sess_2", current_time=100.0)

    # k1 must NOT remain locked!
    assert not mgr.is_locked(k1)
    # k2 remains locked by sess_1
    assert mgr.is_locked(k2)


def test_lock_context_manager():
    """Verifies RAII scoped lock acquisition and automatic release."""
    mgr = ResourceLockManager()
    k1 = ResourceKey(ResourceLockType.LDEV, "0001")

    with mgr.hold_locks([k1], session_id="sess_ctx", current_time=100.0):
        assert mgr.is_locked(k1)

    # Automatically released on exit
    assert not mgr.is_locked(k1)
