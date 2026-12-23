"""Tests for Global-Active Device (GAD) Active-Active Continuous Replication Engine.

Authoritative source: Hitachi Global-Active Device User Guide (MK-98RD9024-19).
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.replication.gad.models import (
    GadIoMode,
    GadPairStatus,
    QuorumDiskStatus,
)


def test_gad_pair_creation_and_mirror_io_mode(phase5_env):
    """Verifies creating a GAD quorum disk, active-active pair, and independent Mirror I/O mode."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    # 1. Create Quorum Disk 0
    quorum = txn.execute_create_gad_quorum(
        quorum_id=0,
        remote_serial=560002,
        external_ldev_id=99,
        read_response_guaranteed_sec=40
    )
    assert quorum.quorum_id == 0
    assert quorum.status == QuorumDiskStatus.NORMAL

    # 2. Create GAD Pair (local LDEV 0x0001 -> remote 560002 LDEV 0x0001)
    gad_pair = txn.execute_create_gad_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        quorum_id=0,
        path_group_id=0
    )
    assert gad_pair.pair_status == GadPairStatus.PAIR
    assert gad_pair.io_mode == GadIoMode.MIRROR

    pair_key = "GAD:0001:560002:0001:Q0:P"
    assert pair_key in state.replication.gad_pairs


def test_gad_independent_pair_status_and_io_mode(phase5_env):
    """Verifies that GAD pair_status and io_mode are strictly decoupled."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    txn.execute_create_gad_quorum(quorum_id=1, remote_serial=560002)
    txn.execute_create_gad_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        quorum_id=1,
        path_group_id=0
    )

    pair_key = "GAD:0001:560002:0001:Q1:P"
    pair = state.replication.gad_pairs[pair_key]

    # Mutate I/O mode to Local while keeping PAIR status
    txn.execute_set_gad_io_mode(local_ldev_id=1, io_mode=GadIoMode.LOCAL)
    assert pair.pair_status == GadPairStatus.PAIR
    assert pair.io_mode == GadIoMode.LOCAL

    # Split pair -> status becomes PSUS, io_mode remains Local
    txn.execute_split_gad_pair(local_ldev_id=1)
    assert pair.pair_status == GadPairStatus.PSUS
    assert pair.io_mode == GadIoMode.LOCAL

    # Resync pair -> status becomes PAIR, io_mode restores to Mirror
    txn.execute_resync_gad_pair(local_ldev_id=1)
    assert pair.pair_status == GadPairStatus.PAIR
    assert pair.io_mode == GadIoMode.MIRROR


def test_gad_quorum_failure_arbitration(phase5_env):
    """Verifies quorum loss triggers primary tiebreak survival in Local I/O mode."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    txn.execute_create_gad_quorum(quorum_id=2, remote_serial=560002)
    txn.execute_create_gad_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        quorum_id=2,
        path_group_id=0
    )

    pair_key = "GAD:0001:560002:0001:Q2:P"
    pair = state.replication.gad_pairs[pair_key]
    assert pair.io_mode == GadIoMode.MIRROR

    # Inject Quorum communication failure
    txn.execute_gad_quorum_failure(quorum_id=2)

    assert state.replication.gad_quorums[2].status == QuorumDiskStatus.COMM_LOST
    assert pair.pair_status == GadPairStatus.PSUS
    assert pair.io_mode == GadIoMode.LOCAL
