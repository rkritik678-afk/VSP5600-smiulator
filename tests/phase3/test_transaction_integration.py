"""Transaction Engine Atomic Rollback & Storage Pipeline Integration Tests."""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.core.locking import ResourceKey, ResourceLockType


def test_atomic_rollback_on_failed_ldev_creation(phase3_env):
    """Verifies that when LDEV creation fails precondition checks, locks are released and state is untouched."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]
    lock_mgr = phase3_env["lock_mgr"]

    initial_ldev_count = len(state.storage.ldevs)

    # Attempt to create LDEV with invalid capacity (exceeds maximum)
    with pytest.raises(PreconditionError):
        txn.execute_create_ldev(
            ldev_id=0x0099,
            size_bytes=999 * 1024 * 1024 * 1024 * 1024,  # Exceeds 256 TB
            pool_id=0
        )

    # State must be untouched
    assert len(state.storage.ldevs) == initial_ldev_count
    assert 0x0099 not in state.storage.ldevs

    # Locks must be completely released
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.LDEV, "0099"))
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.RESOURCE_GROUP, "0"))


def test_atomic_rollback_on_failed_pool_expansion(phase3_env):
    """Verifies that when pool expansion fails, pool capacity is not modified."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    pool = txn.execute_create_pool(pool_id=6, pool_name="ROLLBACK_POOL")
    initial_cap = pool.total_capacity_bytes

    # Attempt to expand with unformatted LDEV
    unformatted = txn.execute_create_ldev(ldev_id=0x0098, size_bytes=10 * 1024 * 1024, parity_group_id="1-1", is_formatted=False)

    with pytest.raises(PreconditionError):
        txn.execute_expand_pool(pool_id=6, pool_vol_ldev_ids=[0x0098])

    assert pool.total_capacity_bytes == initial_cap
    assert 0x0098 not in pool.pool_vols
