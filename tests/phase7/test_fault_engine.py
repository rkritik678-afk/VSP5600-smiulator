"""Tests for Fault Registry, Injection, Lifecycle, Propagation, and Recovery Engine."""

import pytest

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.events.models import EventClassification
from vsp5600.domain.faults.models import (
    FaultDomain,
    FaultLifecycleState,
    FaultSeverity,
    FaultType,
)
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.replication.common.models import RemotePath, RemotePathGroup, RemotePathStatus, RemoteSystem
from vsp5600.domain.replication.gad.models import GadIoMode, GadPair, GadPairStatus, QuorumDisk, QuorumDiskStatus
from vsp5600.domain.replication.truecopy.models import TrueCopyPair, TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrJournal, UrJournalStatus, UniversalReplicatorPair, UrPairStatus
from vsp5600.domain.storage.models import ParityGroupStatus


def test_fault_registry_validation(fault_registry):
    """Verify fault registry validates definitions and request parameters."""
    defn = fault_registry.get_definition(FaultType.DRIVE_FAILURE)
    assert defn.domain == FaultDomain.HARDWARE
    assert defn.target_resource_type == "DRIVE"
    assert defn.default_recovery_type.value == "OPERATOR"

    # Validation should pass for valid drive ID
    fault_registry.validate_fault_request(FaultType.DRIVE_FAILURE, "DRV-00-01")

    # Empty target should fail
    with pytest.raises(PreconditionError):
        fault_registry.validate_fault_request(FaultType.DRIVE_FAILURE, "")


def test_deterministic_fault_injection_and_lifecycle(fault_engine, txn_engine):
    """Verify deterministic fault ID generation, lifecycle, and event publishing."""
    f1 = fault_engine.inject_fault(
        fault_type=FaultType.DRIVE_FAILURE,
        target_id="DRV-00-00",
        severity=FaultSeverity.CRITICAL,
    )

    assert f1.fault_id == "FLT-DRIV-0001"
    assert f1.state == FaultLifecycleState.ACTIVE
    assert txn_engine.state.hardware.drives["DRV-00-00"].status == HardwareStatus.BLOCKED

    # Check event emitted on canonical state
    assert len(txn_engine.state.events) >= 1
    last_evt = txn_engine.state.events[-1]
    assert last_evt["event_type"] == "FAULT_ACTIVATED"
    assert last_evt["fault_id"] == "FLT-DRIV-0001"

    # Recover fault
    recovered = fault_engine.recover_fault(f1.fault_id)
    assert recovered.state == FaultLifecycleState.CLEARED
    assert txn_engine.state.hardware.drives["DRV-00-00"].status == HardwareStatus.NORMAL

    # Verify clearance event
    clear_evt = txn_engine.state.events[-1]
    assert clear_evt["event_type"] == "FAULT_CLEARED"


def test_scheduled_fault_clock_advancement(fault_engine, txn_engine):
    """Verify fault stays SCHEDULED until deterministic clock advances to trigger time."""
    start_time = txn_engine.clock.current_time
    delay = 100.0

    scheduled = fault_engine.schedule_fault(
        fault_type=FaultType.PORT_FAILURE,
        target_id="CL1-A",
        delay_seconds=delay,
    )

    assert scheduled.state == FaultLifecycleState.SCHEDULED
    assert scheduled.trigger_time == start_time + delay
    assert txn_engine.state.connectivity.ports["CL1-A"].state == PortState.NORMAL

    # Advance clock partially (50s) -> still scheduled
    txn_engine.clock.advance(50.0)
    assert scheduled.state == FaultLifecycleState.SCHEDULED
    assert txn_engine.state.connectivity.ports["CL1-A"].state == PortState.NORMAL

    # Advance remaining 50s -> trigger callback fires
    txn_engine.clock.advance(50.0)
    assert scheduled.state == FaultLifecycleState.ACTIVE
    assert txn_engine.state.connectivity.ports["CL1-A"].state == PortState.BLOCKED


def test_truecopy_remote_path_fault_propagation_and_sim(fault_engine, txn_engine):
    """Verify TC path degradation triggers min_paths violation, PSUE transition, and official SIM."""
    # Setup remote path group and TC pair in state
    if 900002 not in txn_engine.state.replication.remote_systems:
        rs = RemoteSystem(
            serial_number=900002,
            model="VSP 5600",
            path_groups={
                1: RemotePathGroup(
                    path_group_id=1,
                    remote_system_serial=900002,
                    min_paths=2,
                    paths={
                        1: RemotePath(path_id="1", local_port_id="CL1-A", remote_port_id="CL1-A", status=RemotePathStatus.NORMAL),
                        2: RemotePath(path_id="2", local_port_id="CL1-B", remote_port_id="CL1-B", status=RemotePathStatus.NORMAL),
                    }
                )
            }
        )
        txn_engine.state.replication.remote_systems[900002] = rs
    else:
        rs = txn_engine.state.replication.remote_systems[900002]
    rpg = rs.path_groups[1]
    rpg.min_paths = 2
    rpg.paths[1].status = RemotePathStatus.NORMAL
    rpg.paths[2].status = RemotePathStatus.NORMAL

    tc_pair = TrueCopyPair(
        local_ldev_id=100,
        remote_serial=900002,
        remote_ldev_id=200,
        path_group_id=1,
        pair_status=TcPairStatus.PAIR,
    )
    txn_engine.state.replication.truecopy_pairs[tc_pair.pair_id] = tc_pair

    # Inject remote path failure on path 1 -> active paths becomes 1 < min_paths (2)
    fault_engine.inject_fault(
        fault_type=FaultType.TC_REMOTE_PATH_FAILED,
        target_id="1",
    )

    assert rpg.paths[1].status == RemotePathStatus.BLOCKED
    assert tc_pair.pair_status == TcPairStatus.PSUE

    # Verify official SIM event
    sim_evts = [e for e in txn_engine.state.events if e["classification"] == EventClassification.OFFICIAL_HITACHI_SIM.value]
    assert len(sim_evts) >= 1
    assert sim_evts[0]["metadata"]["sim_code"] == "2E31"
    assert sim_evts[0]["metadata"]["ref_code"] == "2310"


def test_gad_quorum_loss_propagation_and_independent_io_mode(fault_engine, txn_engine):
    """Verify GAD Quorum loss preserves separate io_mode from pair_status per invariant."""
    q = QuorumDisk(
        quorum_id=1,
        remote_serial=900002,
        status=QuorumDiskStatus.NORMAL,
    )
    txn_engine.state.replication.gad_quorums[1] = q

    gad_p = GadPair(
        local_ldev_id=300,
        remote_serial=900002,
        remote_ldev_id=400,
        quorum_id=1,
        path_group_id=1,
        pair_status=GadPairStatus.PAIR,
        io_mode=GadIoMode.MIRROR,
        is_primary=True,
    )
    gad_s = GadPair(
        local_ldev_id=400,
        remote_serial=900001,
        remote_ldev_id=300,
        quorum_id=1,
        path_group_id=1,
        pair_status=GadPairStatus.PAIR,
        io_mode=GadIoMode.MIRROR,
        is_primary=False,
    )
    txn_engine.state.replication.gad_pairs[gad_p.pair_id] = gad_p
    txn_engine.state.replication.gad_pairs[gad_s.pair_id] = gad_s

    # Inject Quorum loss
    fault_engine.inject_fault(
        fault_type=FaultType.GAD_QUORUM_COMM_LOST,
        target_id="1",
    )

    assert q.status == QuorumDiskStatus.COMM_LOST
    # Invariant: Primary shifts to Local, Secondary shifts to Block
    assert gad_p.io_mode == GadIoMode.LOCAL
    assert gad_s.io_mode == GadIoMode.BLOCK
    # Pair status remains independent
    assert gad_p.pair_status == GadPairStatus.PAIR

    # Verify official GAD Quorum SIM
    sim_evts = [e for e in txn_engine.state.events if e["classification"] == EventClassification.OFFICIAL_HITACHI_SIM.value]
    assert any(e["metadata"]["ref_code"] == "9100" for e in sim_evts)


def test_ur_journal_full_propagation(fault_engine, txn_engine):
    """Verify UR Journal full fault propagates to HALTED state and pair PFUS transition."""
    jnl = UrJournal(
        journal_id=5,
        status=UrJournalStatus.NORMAL,
        usage_percentage=40,
    )
    txn_engine.state.replication.ur_journals[5] = jnl

    ur_pair = UniversalReplicatorPair(
        local_ldev_id=500,
        remote_serial=900002,
        remote_ldev_id=600,
        journal_id=5,
        pair_status=UrPairStatus.PAIR,
    )
    txn_engine.state.replication.ur_pairs[ur_pair.pair_id] = ur_pair

    fault_engine.inject_fault(
        fault_type=FaultType.UR_JOURNAL_FULL,
        target_id="5",
    )

    assert jnl.status == UrJournalStatus.HALTED
    assert jnl.usage_percentage == 100
    assert ur_pair.pair_status == UrPairStatus.PFUS

    # Verify official UR SIM
    sim_evts = [e for e in txn_engine.state.events if e["classification"] == EventClassification.OFFICIAL_HITACHI_SIM.value]
    assert any(e["metadata"]["ref_code"] == "B9A0" for e in sim_evts)
