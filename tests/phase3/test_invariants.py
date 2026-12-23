"""Property and Invariant Verification Tests for VSP 5600 Core Storage Substrate."""

import pytest
from vsp5600.core.errors import PreconditionError


def test_invariant_no_ldev_references_nonexistent_pool(phase3_env):
    """Invariant 1: No LDEV references a non-existent storage pool."""
    state = phase3_env["state"]
    for ldev_id, ldev in state.storage.ldevs.items():
        if ldev.pool_id is not None:
            assert ldev.pool_id in state.storage.pools


def test_invariant_no_pool_references_nonexistent_pool_vol(phase3_env):
    """Invariant 2: No storage pool references a non-existent Pool-VOL."""
    state = phase3_env["state"]
    for pool_id, pool in state.storage.pools.items():
        for pvol_id in pool.pool_vols:
            assert pvol_id in state.storage.ldevs


def test_invariant_no_parity_group_references_nonexistent_drives(phase3_env):
    """Invariant 3: No Parity Group references non-existent physical drives."""
    state = phase3_env["state"]
    for pg_id, pg in state.storage.parity_groups.items():
        for d_id in pg.drive_ids:
            assert d_id in state.hardware.drives
            assert state.hardware.drives[d_id].parity_group_id == pg_id


def test_invariant_drive_single_parity_group_membership(phase3_env):
    """Invariant 4: A drive cannot be simultaneously assigned to multiple Parity Groups."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    assigned_drive = state.storage.parity_groups["1-1"].drive_ids[0]
    free_drives = [f"DRV-01-{i:02d}" for i in range(7)]

    with pytest.raises(PreconditionError):
        txn.execute_create_parity_group(
            pg_id="1-9",
            raid_level="RAID6",
            layout="6D+2P",
            drive_ids=[assigned_drive] + free_drives
        )


def test_invariant_ldev_substrate_validity(phase3_env):
    """Invariant 6: Every LDEV belongs to a valid substrate (pool or parity group)."""
    state = phase3_env["state"]
    for ldev_id, ldev in state.storage.ldevs.items():
        assert (ldev.pool_id is not None) or (ldev.parity_group_id is not None)
        if ldev.pool_id is not None:
            assert ldev.pool_id in state.storage.pools
        if ldev.parity_group_id is not None:
            assert ldev.parity_group_id in state.storage.parity_groups


def test_invariant_resource_group_integrity(phase3_env):
    """Invariant 7: Resource Group references remain valid across resource lifecycle."""
    state = phase3_env["state"]
    for rg_id, rg in state.storage.resource_groups.items():
        for ldev_id in rg.assigned_ldev_ids:
            assert ldev_id in state.storage.ldevs
        for pg_id in rg.assigned_parity_group_ids:
            assert pg_id in state.storage.parity_groups
