"""Tests for Thin Image (TI) Snapshot and Clone Engine.

Authoritative source: Hitachi Thin Image User Guide (MK-98RD9020-16).
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.replication.thinimage.models import TiPairStatus, TiPairType


def test_ti_snapshot_lifecycle(phase5_env):
    """Verifies creating, splitting, restoring, and deleting a Thin Image snapshot."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    # 1. Create Snapshot 0 (P-VOL 0x0001 -> S-VOL 0x0002)
    snap = txn.execute_create_ti_snapshot(
        pvol_id=1,
        svol_id=2,
        pool_id=1,
        snapshot_id=0,
        group_name="DB_BACKUP_GRP"
    )
    assert snap.pair_status == TiPairStatus.PAIR
    pair_key = "0001:0002:SNAP0"
    assert pair_key in state.replication.thinimage_pairs

    # 2. Split Snapshot (point-in-time isolation)
    snap_split = txn.execute_split_ti_snapshot(pvol_id=1, snapshot_id=0)
    assert snap_split.pair_status == TiPairStatus.PSUS
    assert snap_split.split_at is not None

    # 3. Restore Snapshot
    snap_restored = txn.execute_restore_ti_snapshot(pvol_id=1, snapshot_id=0)
    assert snap_restored.pair_status == TiPairStatus.PAIR

    # 4. Delete Snapshot
    txn.execute_delete_ti_snapshot(pvol_id=1, snapshot_id=0)
    assert pair_key not in state.replication.thinimage_pairs


def test_ti_clone_creation_and_completion(phase5_env):
    """Verifies creating a Thin Image full-copy clone and background progression."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    clone = txn.execute_create_ti_clone(
        pvol_id=1,
        svol_id=3,
        pool_id=1,
        snapshot_id=10
    )
    assert clone.pair_type == TiPairType.CLONE
    assert clone.pair_status == TiPairStatus.COPY
    assert clone.sync_percentage == 0

    pair_key = "0001:0003:CLONE10"

    # Advance clock past background copy duration (10s)
    clock.advance(11.0)
    c = state.replication.thinimage_pairs[pair_key]
    assert c.pair_status == TiPairStatus.PAIR
    assert c.sync_percentage == 100


def test_ti_duplicate_snapshot_id_rejection(phase5_env):
    """Verifies duplicate snapshot ID for the same P-VOL is rejected."""
    txn = phase5_env["txn_engine"]

    txn.execute_create_ti_snapshot(pvol_id=1, svol_id=2, pool_id=1, snapshot_id=5)

    with pytest.raises(PreconditionError) as exc:
        txn.execute_create_ti_snapshot(pvol_id=1, svol_id=3, pool_id=1, snapshot_id=5)
    assert "already exists" in str(exc.value)
