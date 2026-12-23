"""Tests for Deterministic Replay of Replication Workloads.

Authoritative source: Architecture Specification.
"""

import pytest
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine


def _run_replication_workload(env):
    txn = env["txn_engine"]
    clock = env["clock"]

    # 1. Setup Storage Pool 1
    txn.execute_create_pool(pool_id=1, pool_name="REP_POOL")

    # 2. Setup Remote Infrastructure
    txn.execute_add_remote_system(serial_number=560002)
    txn.execute_add_remote_path_group(remote_serial=560002, path_group_id=0)
    txn.execute_add_remote_path(remote_serial=560002, path_group_id=0, local_port_id="CL1-A", remote_port_id="CL1-A")

    # 3. Create SI, TC, and GAD Pairs
    txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)
    txn.execute_create_tc_pair(local_ldev_id=3, remote_serial=560002, remote_ldev_id=3, path_group_id=0)
    txn.execute_create_gad_quorum(quorum_id=0, remote_serial=560002)
    txn.execute_create_gad_pair(local_ldev_id=4, remote_serial=560002, remote_ldev_id=4, quorum_id=0, path_group_id=0)

    clock.advance(15.0)


def test_replication_deterministic_replay():
    """Verifies that two parallel state engines executing identical replication workloads produce identical state."""
    clock1 = SimulationClock(start_time=1700000000.0)
    state1 = CanonicalStateTree.create_default()
    lock1 = ResourceLockManager()
    txn1 = TransactionEngine(state1, clock1, lock1)
    env1 = {"state": state1, "txn_engine": txn1, "clock": clock1}

    clock2 = SimulationClock(start_time=1700000000.0)
    state2 = CanonicalStateTree.create_default()
    lock2 = ResourceLockManager()
    txn2 = TransactionEngine(state2, clock2, lock2)
    env2 = {"state": state2, "txn_engine": txn2, "clock": clock2}

    _run_replication_workload(env1)
    _run_replication_workload(env2)

    assert state1.replication.to_dict() == state2.replication.to_dict()
