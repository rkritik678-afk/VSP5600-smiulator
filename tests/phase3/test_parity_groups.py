"""Parity Group Creation, Lifecycle, and Dependency Tests."""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.storage.models import ParityGroupStatus


def test_parity_group_creation_lifecycle(phase3_env):
    """Verifies creating a Parity Group via transaction engine updates drives and state atomically."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    # Use available drives from NBX-01: DRV-01-00 to DRV-01-07
    drives = [f"DRV-01-{i:02d}" for i in range(8)]
    for d_id in drives:
        assert state.hardware.drives[d_id].parity_group_id is None

    pg = txn.execute_create_parity_group(
        pg_id="1-2",
        raid_level="RAID6",
        layout="6D+2P",
        drive_ids=drives,
        resource_group_id=0
    )

    assert pg.pg_id == "1-2"
    assert pg.status == ParityGroupStatus.NORMAL
    assert "1-2" in state.storage.parity_groups

    # Verify drive associations
    for d_id in drives:
        assert state.hardware.drives[d_id].parity_group_id == "1-2"


def test_parity_group_duplicate_rejection(phase3_env):
    """Verifies duplicate Parity Group ID is rejected."""
    txn = phase3_env["txn_engine"]
    drives = [f"DRV-01-{i:02d}" for i in range(8)]

    with pytest.raises(PreconditionError):
        # 1-1 already exists in default state
        txn.execute_create_parity_group(
            pg_id="1-1",
            raid_level="RAID6",
            layout="6D+2P",
            drive_ids=drives
        )


def test_parity_group_spare_drive_rejection(phase3_env):
    """Verifies attempting to create a Parity Group using designated spare drives is rejected."""
    txn = phase3_env["txn_engine"]
    # DRV-00-22 and DRV-00-23 are spares
    spare_drives = [f"DRV-00-{i:02d}" for i in range(16, 24)]

    with pytest.raises(PreconditionError):
        txn.execute_create_parity_group(
            pg_id="1-3",
            raid_level="RAID6",
            layout="6D+2P",
            drive_ids=spare_drives
        )


def test_parity_group_deletion_with_bound_ldevs_rejection(phase3_env):
    """Verifies deleting a Parity Group with active bound LDEVs is rejected."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    # Bind a mock LDEV to PG 1-1
    state.storage.parity_groups["1-1"].bound_ldev_ids.append(0x0001)

    with pytest.raises(PreconditionError):
        txn.execute_delete_parity_group(pg_id="1-1")


def test_parity_group_deletion_success(phase3_env):
    """Verifies successful deletion of unreferenced Parity Group clears drive bindings."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    # Ensure PG 1-1 has no bound LDEVs
    state.storage.parity_groups["1-1"].bound_ldev_ids.clear()
    drives = list(state.storage.parity_groups["1-1"].drive_ids)

    txn.execute_delete_parity_group(pg_id="1-1")

    assert "1-1" not in state.storage.parity_groups
    for d_id in drives:
        assert state.hardware.drives[d_id].parity_group_id is None
