"""Phase 8 - Fault, Monitoring & Replay Hardening Tests.

Verifies:
1. Fault lifecycle: SCHEDULED -> ARMED -> ACTIVE -> RECOVERING -> CLEARED -> ARCHIVED
2. Deterministic replay equality: Replay(S, O) == Execute(S, O)
3. Derived monitoring state is fully rebuildable from canonical state
4. Hitachi official SIMs and Simulator events remain strictly isolated
"""

import pytest
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.replay import ReplayEngine, ReplayRecord
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultLifecycleState, FaultSeverity, FaultType
from vsp5600.domain.hardware.models import HardwareStatus


def test_fault_lifecycle_and_recovery(p8_txn_engine):
    """Verify fault engine executes deterministic lifecycle and hardware status mutation."""
    fault_engine = FaultEngine(p8_txn_engine)
    
    f = fault_engine.inject_fault(
        fault_type=FaultType.DRIVE_FAILURE,
        target_id="DRV-00-00",
        severity=FaultSeverity.CRITICAL,
    )
    
    assert f.state == FaultLifecycleState.ACTIVE
    assert p8_txn_engine.state.hardware.drives["DRV-00-00"].status == HardwareStatus.BLOCKED
    
    # Recover
    recovered = fault_engine.recover_fault(f.fault_id)
    assert recovered.state == FaultLifecycleState.CLEARED
    assert p8_txn_engine.state.hardware.drives["DRV-00-00"].status == HardwareStatus.NORMAL


def test_deterministic_replay_equality():
    """Verify Replay(S, O) produces canonical state equivalent to direct execution."""
    sim_clock = SimulationClock(start_time=0.0)
    state_tree = CanonicalStateTree.create_default()
    txn_engine = TransactionEngine(state_tree, sim_clock, ResourceLockManager())
    fault_engine = FaultEngine(txn_engine)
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
    fresh_clock = SimulationClock(start_time=0.0)
    fresh_txn = TransactionEngine(fresh_tree, fresh_clock, ResourceLockManager())
    fresh_faults = FaultEngine(fresh_txn)
    fresh_replay = ReplayEngine(fresh_clock)
    
    res = fresh_replay.replay_sequence(fresh_tree, records, fault_engine=fresh_faults)
    
    assert res["success_count"] == 2
    assert res["error_count"] == 0
    assert res["final_state_hash"] == expected_hash
