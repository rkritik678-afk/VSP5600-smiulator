"""Tests for TrueCopy (TC) Synchronous Remote Replication Engine.

Authoritative source: Hitachi TrueCopy User Guide (MK-98RD9022-08).
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.replication.common.models import RemotePathStatus
from vsp5600.domain.replication.truecopy.models import TcFenceLevel, TcPairStatus


def test_tc_pair_lifecycle(phase5_env):
    """Verifies creating, synchronizing, splitting, resyncing, and deleting a TrueCopy pair."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    # 1. Create TrueCopy pair (local LDEV 0x0001 -> remote serial 560002 LDEV 0x0001)
    tc_pair = txn.execute_create_tc_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        path_group_id=0,
        fence_level=TcFenceLevel.NEVER
    )
    assert tc_pair.pair_status == TcPairStatus.COPY
    pair_key = "TC:0001:560002:0001:P"
    assert pair_key in state.replication.truecopy_pairs

    # Advance clock to complete initial sync (10s)
    clock.advance(11.0)
    p = state.replication.truecopy_pairs[pair_key]
    assert p.pair_status == TcPairStatus.PAIR
    assert p.sync_percentage == 100

    # 2. Split Pair
    split_pair = txn.execute_split_tc_pair(local_ldev_id=1)
    assert split_pair.pair_status == TcPairStatus.PSUS

    # 3. Resync Pair
    resync_pair = txn.execute_resync_tc_pair(local_ldev_id=1)
    assert resync_pair.pair_status == TcPairStatus.PAIR

    # 4. Delete Pair
    txn.execute_delete_tc_pair(local_ldev_id=1)
    assert pair_key not in state.replication.truecopy_pairs


def test_tc_path_failure_propagation(phase5_env):
    """Verifies that all remote paths failing transitions TrueCopy pair to PSUE."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    txn.execute_create_tc_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        path_group_id=0
    )
    clock.advance(11.0)
    pair_key = "TC:0001:560002:0001:P"
    assert state.replication.truecopy_pairs[pair_key].pair_status == TcPairStatus.PAIR

    # Fail both paths in path group 0 (min_paths=1)
    txn.execute_set_remote_path_state(
        remote_serial=560002,
        path_group_id=0,
        path_id="CL1-A:CL1-A",
        status=RemotePathStatus.FAILED
    )
    txn.execute_set_remote_path_state(
        remote_serial=560002,
        path_group_id=0,
        path_id="CL2-A:CL2-A",
        status=RemotePathStatus.FAILED
    )

    # Pair should transition to PSUE
    assert state.replication.truecopy_pairs[pair_key].pair_status == TcPairStatus.PSUE
