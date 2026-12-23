"""Pool-VOL Assignment, Compatibility, and Pool Expansion Tests."""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.storage.models import LdevStatus, LogicalDevice, PoolType


def test_pool_expansion_with_formatted_ldev(phase3_env):
    """Verifies adding a formatted Basic LDEV to a storage pool as a Pool-VOL."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    # 1. Create a Basic LDEV on PG 1-1
    basic_ldev = txn.execute_create_ldev(
        ldev_id=0x0100,
        size_bytes=50 * 1024 * 1024 * 1024,  # 50 GB
        name="BASIC_POOL_VOL",
        parity_group_id="1-1",
        is_formatted=True
    )
    assert basic_ldev.is_pool_vol is False

    # 2. Create target Pool 2
    pool = txn.execute_create_pool(pool_id=2, pool_name="EXPANDABLE_POOL")
    assert pool.total_capacity_bytes == 0

    # 3. Expand Pool 2 with LDEV 0x0100
    expanded = txn.execute_expand_pool(pool_id=2, pool_vol_ldev_ids=[0x0100])
    assert expanded.total_capacity_bytes == 50 * 1024 * 1024 * 1024
    assert 0x0100 in expanded.pool_vols
    assert state.storage.ldevs[0x0100].is_pool_vol is True


def test_pool_expansion_unformatted_ldev_rejection(phase3_env):
    """Verifies unformatted LDEVs cannot be added to a pool."""
    txn = phase3_env["txn_engine"]

    unformatted_ldev = txn.execute_create_ldev(
        ldev_id=0x0101,
        size_bytes=50 * 1024 * 1024 * 1024,
        parity_group_id="1-1",
        is_formatted=False
    )
    txn.execute_create_pool(pool_id=3, pool_name="TEST_POOL_3")

    with pytest.raises(PreconditionError):
        txn.execute_expand_pool(pool_id=3, pool_vol_ldev_ids=[0x0101])


def test_pool_expansion_dp_vol_rejection(phase3_env):
    """Verifies a DP-VOL cannot be used as a Pool-VOL."""
    txn = phase3_env["txn_engine"]
    # LDEV 0x0001 is a DP-VOL on Pool 0
    txn.execute_create_pool(pool_id=4, pool_name="TEST_POOL_4")

    with pytest.raises(PreconditionError):
        txn.execute_expand_pool(pool_id=4, pool_vol_ldev_ids=[0x0001])
