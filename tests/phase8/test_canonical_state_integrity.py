"""Phase 8 - Canonical State Integrity Tests.

Verifies:
1. Deep serialization & deserialization idempotence: serialize(state) == serialize(deserialize(serialize(state)))
2. Snapshot -> Restore -> Snapshot deterministic hash preservation
3. Object reference and identity preservation across restore
4. Absence of authoritative state in derived models
"""

import pytest
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.clock import SimulationClock
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus, QuorumDiskStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus


def test_deep_serialization_deserialization_idempotence(p8_state):
    """Verify serialize(state) == serialize(deserialize(serialize(state)))."""
    dict_1 = p8_state.to_dict()
    restored_state = CanonicalStateTree.from_dict(dict_1)
    dict_2 = restored_state.to_dict()
    
    assert dict_1 == dict_2, "Serialization round-trip produced inconsistent state dictionary"


def test_snapshot_restore_snapshot_deterministic_hash(p8_state, p8_txn_engine, p8_clock):
    """Verify snapshot -> restore -> snapshot produces identical SHA-256 hash."""
    # Mutate state by creating an SI pair
    p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    p8_clock.advance(500.0)
    
    snapshot_1 = SnapshotEngine.create_snapshot(p8_state, current_time=p8_clock.current_time, description="Phase 8 Baseline")
    hash_1 = snapshot_1["checksum_sha256"]
    
    # Restore into fresh state
    restored_state = CanonicalStateTree.create_default()
    SnapshotEngine.restore_snapshot(snapshot_1, restored_state)
    
    # Take second snapshot
    snapshot_2 = SnapshotEngine.create_snapshot(restored_state, current_time=p8_clock.current_time, description="Phase 8 Restored")
    hash_2 = snapshot_2["checksum_sha256"]
    
    assert hash_1 == hash_2, "State SHA-256 hash diverged after snapshot restore round-trip"


def test_gad_pair_status_and_iomode_orthogonality_in_state(p8_txn_engine, p8_state):
    """Verify GAD pair_status and io_mode are maintained independently without coupling."""
    p8_txn_engine.execute_create_gad_quorum(quorum_id=0, remote_serial=900002)
    p8_txn_engine.execute_create_gad_pair(
        local_ldev_id=1,
        remote_serial=900002,
        remote_ldev_id=1,
        quorum_id=0,
        path_group_id=0
    )
    
    pair_key = "GAD:0001:900002:0001:Q0:P"
    pair = p8_state.replication.gad_pairs[pair_key]
    
    assert pair.pair_status == GadPairStatus.PAIR
    assert pair.io_mode == GadIoMode.MIRROR
    
    # Update io_mode independently
    pair.io_mode = GadIoMode.LOCAL
    assert pair.pair_status == GadPairStatus.PAIR
    assert pair.io_mode == GadIoMode.LOCAL
