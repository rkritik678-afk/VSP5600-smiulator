"""Fixtures for Phase 5 Replication Engine Tests."""

import pytest
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine


@pytest.fixture
def phase5_env():
    """Provides a fresh CanonicalStateTree with storage, connectivity, and remote baseline."""
    clock = SimulationClock(start_time=1700000000.0)
    state = CanonicalStateTree.create_default()
    lock_mgr = ResourceLockManager()
    txn_engine = TransactionEngine(state, clock, lock_mgr)

    # 1. Create a storage pool for Dynamic Provisioning and Thin Image (Pool 1)
    txn_engine.execute_create_pool(
        pool_id=1,
        pool_name="TEST_DP_POOL",
        warning_threshold_pct=80,
        depletion_threshold_pct=100
    )

    # 4. Set up Remote Partner System (Serial 560002) and Path Group 0
    txn_engine.execute_add_remote_system(serial_number=560002, model="VSP 5600")
    txn_engine.execute_add_remote_path_group(
        remote_serial=560002,
        path_group_id=0,
        min_paths=1,
        rio_mih_seconds=15,
        blocked_path_monitoring_seconds=40
    )
    txn_engine.execute_add_remote_path(
        remote_serial=560002,
        path_group_id=0,
        local_port_id="CL1-A",
        remote_port_id="CL1-A",
        rtt_ms=1
    )
    txn_engine.execute_add_remote_path(
        remote_serial=560002,
        path_group_id=0,
        local_port_id="CL2-A",
        remote_port_id="CL2-A",
        rtt_ms=1
    )

    return {
        "state": state,
        "clock": clock,
        "lock_mgr": lock_mgr,
        "txn_engine": txn_engine,
    }
