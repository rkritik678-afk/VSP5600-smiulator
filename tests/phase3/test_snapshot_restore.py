"""Snapshot and Restore Fidelity Tests for Hardware & Core Storage Substrate."""

import pytest
from vsp5600.domain.storage.models import LdevStatus, PoolType


def test_hardware_and_storage_snapshot_fidelity(phase3_env):
    """Verifies that state snapshots capture hardware, pools, PGs, LDEVs, RGs, and VSMs accurately."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    # Mutate state: create new RG, new Pool, new LDEV, new VSM
    rg = txn.execute_create_resource_group(resource_group_id=5, name="SNAP_RG")
    pool = txn.execute_create_pool(pool_id=7, pool_name="SNAP_POOL")
    ldev = txn.execute_create_ldev(ldev_id=0x0500, size_bytes=20 * 1024 * 1024 * 1024, pool_id=7, resource_group_id=5)
    vsm = txn.execute_create_vsm(vsm_id=2, vsm_name="SNAP_VSM", virtual_serial_number=900005, resource_group_ids=[5])

    # 1. Take snapshot
    snapshot = state.create_snapshot()

    # 2. Perform disruptive mutations
    txn.execute_delete_ldev(ldev_id=0x0500)
    txn.execute_delete_pool(pool_id=7)
    txn.execute_delete_resource_group(resource_group_id=5)

    assert 0x0500 not in state.storage.ldevs
    assert 7 not in state.storage.pools
    assert 5 not in state.storage.resource_groups

    # 3. Restore snapshot
    state.restore_snapshot(snapshot)

    # 4. Verify complete restoration
    assert 0x0500 in state.storage.ldevs
    assert state.storage.ldevs[0x0500].size_bytes == 20 * 1024 * 1024 * 1024
    assert 7 in state.storage.pools
    assert 5 in state.storage.resource_groups
    assert 2 in state.storage.vsms
    assert state.to_dict() == snapshot
