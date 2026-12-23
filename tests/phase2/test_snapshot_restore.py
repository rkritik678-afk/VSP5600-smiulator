"""Snapshot, Restore & State Rollback Verification Tests."""

from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.replication.shadowimage import SiPairStatus


def test_snapshot_capture_and_restore_fidelity(phase2_env):
    """Verifies that capturing a state snapshot, mutating the state, and restoring brings the system back to exact state."""
    txn = phase2_env["txn_engine"]
    state = phase2_env["state"]
    clock = phase2_env["clock"]

    # 1. Create pair and reach PAIR status
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    clock.advance(100.0)
    assert state.replication.shadowimage_pairs["0001:0002:MU0"].pair_status == SiPairStatus.PAIR

    # 2. Capture snapshot
    snapshot_data = state.create_snapshot()

    # 3. Perform disruptive mutations
    # Mutation A: Create second pair
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0003, mu_number=1, copy_pace=15)
    # Mutation B: Split first pair
    txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0)
    clock.advance(20.0)

    # State now has 2 pairs and first is PSUS
    assert len(state.replication.shadowimage_pairs) == 2
    assert state.replication.shadowimage_pairs["0001:0002:MU0"].pair_status == SiPairStatus.PSUS

    # 4. Restore snapshot
    state.restore_snapshot(snapshot_data)

    # 5. Verify restored state matches original snapshot exactly
    assert len(state.replication.shadowimage_pairs) == 1
    assert "0001:0002:MU0" in state.replication.shadowimage_pairs
    assert "0001:0003:MU1" not in state.replication.shadowimage_pairs
    assert state.replication.shadowimage_pairs["0001:0002:MU0"].pair_status == SiPairStatus.PAIR
    assert state.to_dict() == snapshot_data
