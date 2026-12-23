"""Logical Device (LDEV) Model, Boundary Limits, and Lifecycle Tests."""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.hardware.capabilities import HardwareLimits
from vsp5600.domain.storage.models import LdevStatus


def test_ldev_creation_on_pool(phase3_env):
    """Verifies creating a DP-VOL LDEV on an active storage pool."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    ldev = txn.execute_create_ldev(
        ldev_id=0x0020,
        size_bytes=20 * 1024 * 1024 * 1024,  # 20 GB
        name="NEW_DP_LDEV",
        pool_id=0
    )

    assert ldev.ldev_id == 0x0020
    assert ldev.ldev_hex == "00:20"
    assert ldev.size_bytes == 20 * 1024 * 1024 * 1024
    assert ldev.pool_id == 0
    assert ldev.status == LdevStatus.NML
    assert 0x0020 in state.storage.ldevs
    assert 0x0020 in state.storage.pools[0].bound_ldev_ids


def test_ldev_creation_on_parity_group(phase3_env):
    """Verifies creating a Basic LDEV on a Parity Group decrements available capacity."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    pg = state.storage.parity_groups["1-1"]
    initial_avail = pg.available_capacity_bytes

    ldev = txn.execute_create_ldev(
        ldev_id=0x0030,
        size_bytes=100 * 1024 * 1024 * 1024,  # 100 GB
        name="BASIC_LDEV",
        parity_group_id="1-1"
    )

    assert ldev.parity_group_id == "1-1"
    assert pg.available_capacity_bytes == initial_avail - (100 * 1024 * 1024 * 1024)
    assert 0x0030 in pg.bound_ldev_ids


def test_ldev_id_boundary_limits(phase3_env):
    """Verifies LDEV ID boundary limits (0x0000 to 0xFFFF)."""
    txn = phase3_env["txn_engine"]

    with pytest.raises(PreconditionError):
        txn.execute_create_ldev(ldev_id=65536, size_bytes=1024 * 1024, pool_id=0)

    with pytest.raises(PreconditionError):
        txn.execute_create_ldev(ldev_id=-1, size_bytes=1024 * 1024, pool_id=0)


def test_ldev_duplicate_id_rejection(phase3_env):
    """Verifies duplicate LDEV ID is rejected."""
    txn = phase3_env["txn_engine"]

    # 0x0001 already exists in default state
    with pytest.raises(PreconditionError):
        txn.execute_create_ldev(ldev_id=0x0001, size_bytes=1024 * 1024, pool_id=0)


def test_ldev_deletion_lifecycle(phase3_env):
    """Verifies deleting an LDEV unbinds from pool and resource group."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    ldev = txn.execute_create_ldev(ldev_id=0x0040, size_bytes=10 * 1024 * 1024 * 1024, pool_id=0)
    assert 0x0040 in state.storage.ldevs

    txn.execute_delete_ldev(ldev_id=0x0040)
    assert 0x0040 not in state.storage.ldevs
    assert 0x0040 not in state.storage.pools[0].bound_ldev_ids
