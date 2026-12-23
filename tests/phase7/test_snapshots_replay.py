"""Tests for Snapshot Versioning, SHA-256 Integrity, Atomic Restore, and Replay Engine."""

import pytest

from vsp5600.core.errors import PreconditionError
from vsp5600.core.replay import ReplayEngine, ReplayRecord
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultType
from vsp5600.domain.hardware.models import HardwareStatus


def test_snapshot_versioning_and_integrity(state_tree):
    """Verify snapshot includes versioning and SHA-256 state checksum."""
    snap = SnapshotEngine.create_snapshot(state_tree, description="Baseline Test Snapshot")

    assert snap["schema_version"] == "1.2.0"
    assert "checksum_sha256" in snap
    assert snap["description"] == "Baseline Test Snapshot"
    assert "state_tree" in snap

    # Validation should pass on untampered snapshot
    SnapshotEngine.validate_snapshot(snap)


def test_snapshot_tamper_detection(state_tree):
    """Verify corrupted/tampered snapshot fails SHA-256 integrity check."""
    snap = SnapshotEngine.create_snapshot(state_tree)

    # Tamper with snapshot state payload
    pool_id = next(iter(snap["state_tree"]["storage"]["pools"].keys()))
    snap["state_tree"]["storage"]["pools"][pool_id]["status"] = "CORRUPTED"

    with pytest.raises(PreconditionError, match="Integrity checksum mismatch"):
        SnapshotEngine.validate_snapshot(snap)


def test_atomic_snapshot_restore(state_tree):
    """Verify atomic restore restores modified array state back to snapshot baseline."""
    # Baseline snapshot
    baseline_snap = SnapshotEngine.create_snapshot(state_tree)

    # Modify state
    state_tree.hardware.drives["DRV-00-00"].status = HardwareStatus.BLOCKED
    state_tree.connectivity.ports["CL1-A"].state = PortState.BLOCKED
    assert state_tree.hardware.drives["DRV-00-00"].status == HardwareStatus.BLOCKED

    # Atomic Restore
    SnapshotEngine.restore_snapshot(state_tree, baseline_snap)

    # Verify state restored
    assert state_tree.hardware.drives["DRV-00-00"].status == HardwareStatus.NORMAL
    assert state_tree.connectivity.ports["CL1-A"].state == PortState.NORMAL


def test_deterministic_replay_engine(state_tree, sim_clock, txn_engine, fault_engine):
    """Verify Replay(S, O) produces canonical state equivalent to direct execution."""
    replay = ReplayEngine(sim_clock)

    # 1. Direct Execution
    sim_clock.advance(10.0)
    f1 = fault_engine.inject_fault(
        fault_type=FaultType.DRIVE_FAILURE,
        target_id="DRV-00-01",
    )
    sim_clock.advance(20.0)
    fault_engine.recover_fault(f1.fault_id)

    expected_hash = SnapshotEngine.compute_state_hash(state_tree)

    # 2. Record operation sequence for replay
    records = [
        ReplayRecord(
            record_id="REC-000001",
            simulation_time=10,
            interface_type="FAULT",
            operation="inject",
            parameters={
                "fault_type": FaultType.DRIVE_FAILURE,
                "target_id": "DRV-00-01",
            },
        ),
        ReplayRecord(
            record_id="REC-000002",
            simulation_time=30,
            interface_type="FAULT",
            operation="recover",
            parameters={
                "fault_id": "FLT-DRIV-0001",
            },
        ),
    ]

    # 3. Replay against fresh state baseline
    fresh_tree = CanonicalStateTree.create_default()
    fresh_clock = type(sim_clock)()
    fresh_txn = type(txn_engine)(state=fresh_tree, lock_manager=txn_engine.locks, clock=fresh_clock)
    fresh_faults = FaultEngine(fresh_txn)
    fresh_replay = ReplayEngine(fresh_clock)

    res = fresh_replay.replay_sequence(fresh_tree, records, fault_engine=fresh_faults)

    assert res["success_count"] == 2
    assert res["error_count"] == 0
    assert res["final_state_hash"] == expected_hash
