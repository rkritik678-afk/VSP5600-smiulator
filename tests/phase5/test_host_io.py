"""Tests for Replication-Host I/O Accessibility Integration.

Authoritative source: Provisioning Guide (MK-98RD9015-13) & User Guides.
"""

import pytest
from vsp5600.domain.replication.gad.models import GadIoMode
from vsp5600.domain.replication.integration.host_visibility import evaluate_ldev_host_access
from vsp5600.domain.replication.shadowimage import SiSplitMode


def test_host_io_access_lifecycle_with_shadowimage(phase5_env):
    """Verifies host I/O accessibility changes across ShadowImage synchronization and split."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    # 1. Unpaired LDEV 0x0002 is Read/Write
    assert evaluate_ldev_host_access(2, state.replication) == "READ_WRITE"

    # 2. Pair created -> S-VOL (0x0002) is Blocked
    txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)
    assert evaluate_ldev_host_access(2, state.replication) == "BLOCKED"
    assert evaluate_ldev_host_access(1, state.replication) == "READ_WRITE"

    clock.advance(400.0)
    assert evaluate_ldev_host_access(2, state.replication) == "BLOCKED"

    # 3. Steady Split completed -> S-VOL becomes Read/Write
    txn.execute_si_pairsplit(pvol_id=1, mu_number=0, split_mode=SiSplitMode.STEADY)
    clock.advance(11.0)
    assert evaluate_ldev_host_access(2, state.replication) == "READ_WRITE"


def test_host_io_access_lifecycle_with_gad(phase5_env):
    """Verifies host I/O accessibility follows GAD independent I/O modes."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    txn.execute_create_gad_quorum(quorum_id=0, remote_serial=560002)
    txn.execute_create_gad_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        quorum_id=0,
        path_group_id=0
    )

    # In Mirror I/O mode -> READ_WRITE
    assert evaluate_ldev_host_access(1, state.replication) == "READ_WRITE"

    # In Block I/O mode -> BLOCKED
    txn.execute_set_gad_io_mode(local_ldev_id=1, io_mode=GadIoMode.BLOCK)
    assert evaluate_ldev_host_access(1, state.replication) == "BLOCKED"
