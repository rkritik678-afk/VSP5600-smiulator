"""Storage Pool Lifecycle and Threshold Management Tests."""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.hardware.capabilities import HardwareLimits
from vsp5600.domain.storage.models import PoolStatus, PoolType


def test_storage_pool_creation_lifecycle(phase3_env):
    """Verifies creating a Dynamic Provisioning storage pool."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    pool = txn.execute_create_pool(
        pool_id=1,
        pool_name="DP_POOL_1",
        pool_type=PoolType.DP,
        warning_threshold_pct=75,
        depletion_threshold_pct=95
    )

    assert pool.pool_id == 1
    assert pool.pool_name == "DP_POOL_1"
    assert pool.warning_threshold_pct == 75
    assert pool.depletion_threshold_pct == 95
    assert pool.status == PoolStatus.NORMAL
    assert 1 in state.storage.pools


def test_storage_pool_id_limit_validation(phase3_env):
    """Verifies pool IDs must fall within documented range (0..127)."""
    txn = phase3_env["txn_engine"]

    with pytest.raises(PreconditionError):
        txn.execute_create_pool(pool_id=128, pool_name="OUT_OF_BOUNDS")

    with pytest.raises(PreconditionError):
        txn.execute_create_pool(pool_id=-1, pool_name="NEGATIVE_ID")


def test_storage_pool_deletion_with_bound_dp_vols_rejection(phase3_env):
    """Verifies deleting a storage pool with active bound DP-VOLs is rejected."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    # Pool 0 in default state has bound LDEVs
    assert len(state.storage.pools[0].bound_ldev_ids) > 0

    with pytest.raises(PreconditionError):
        txn.execute_delete_pool(pool_id=0)


def test_storage_pool_deletion_success(phase3_env):
    """Verifies successful deletion of an empty pool."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    txn.execute_create_pool(pool_id=5, pool_name="EMPTY_POOL")
    assert 5 in state.storage.pools

    txn.execute_delete_pool(pool_id=5)
    assert 5 not in state.storage.pools
