"""Tests for Canonical State Snapshot and Deterministic Restore for Phase 5.

Authoritative source: Architecture Specification.
"""

import pytest
from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus
from vsp5600.domain.replication.thinimage.models import TiPairStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrPairStatus


def test_replication_state_snapshot_and_restore(phase5_env):
    """Verifies that all 5 replication products serialize and deserialize with 100% fidelity."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    # 1. Create SI pair
    txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)

    # 2. Create TI snapshot
    txn.execute_create_ti_snapshot(pvol_id=1, svol_id=3, pool_id=1, snapshot_id=0)

    # 3. Create TC pair
    txn.execute_create_tc_pair(local_ldev_id=4, remote_serial=560002, remote_ldev_id=4, path_group_id=0)

    # 4. Create UR journal & pair
    txn.execute_create_ur_journal(journal_id=5, is_master=True)
    txn.execute_add_journal_volume(journal_id=5, ldev_id=8)
    txn.execute_create_ur_pair(local_ldev_id=6, remote_serial=560002, remote_ldev_id=6, journal_id=5, mirror_id=0)

    # 5. Create GAD quorum & pair
    txn.execute_create_gad_quorum(quorum_id=0, remote_serial=560002)
    txn.execute_create_gad_pair(local_ldev_id=7, remote_serial=560002, remote_ldev_id=7, quorum_id=0, path_group_id=0)

    # Fast forward clock past initial copy durations
    clock.advance(400.0)

    # 6. Take canonical snapshot
    snapshot = state.to_dict()

    # 7. Restore snapshot into fresh canonical state tree
    restored = CanonicalStateTree.from_dict(snapshot)

    # 8. Assert all pairs restored exactly
    assert "0001:0002:MU0" in restored.replication.shadowimage_pairs
    assert restored.replication.shadowimage_pairs["0001:0002:MU0"].pair_status == SiPairStatus.PAIR

    assert "0001:0003:SNAP0" in restored.replication.thinimage_pairs
    assert restored.replication.thinimage_pairs["0001:0003:SNAP0"].pair_status == TiPairStatus.PAIR

    assert "TC:0004:560002:0004:P" in restored.replication.truecopy_pairs
    assert restored.replication.truecopy_pairs["TC:0004:560002:0004:P"].pair_status == TcPairStatus.PAIR

    assert 5 in restored.replication.ur_journals
    assert "UR:0006:J5:M0:P" in restored.replication.ur_pairs
    assert restored.replication.ur_pairs["UR:0006:J5:M0:P"].pair_status == UrPairStatus.PAIR

    assert 0 in restored.replication.gad_quorums
    assert "GAD:0007:560002:0007:Q0:P" in restored.replication.gad_pairs
    assert restored.replication.gad_pairs["GAD:0007:560002:0007:Q0:P"].io_mode == GadIoMode.MIRROR

    # Roundtrip dictionary equality
    roundtrip = restored.to_dict()
    assert snapshot["replication"] == roundtrip["replication"]
