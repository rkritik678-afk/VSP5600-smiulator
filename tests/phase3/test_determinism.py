"""Deterministic Replay Tests for Phase 3 Core Storage Substrate."""

import pytest
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.storage.models import PoolType


def run_workload():
    """Executes a fixed series of storage mutations."""
    state = CanonicalStateTree.create_default()
    clock = SimulationClock(start_time=1700000000.0)
    lock_mgr = ResourceLockManager()
    txn = TransactionEngine(state=state, clock=clock, lock_manager=lock_mgr)

    # 1. Create Parity Group
    drives = [f"DRV-01-{i:02d}" for i in range(8)]
    txn.execute_create_parity_group(pg_id="1-2", raid_level="RAID6", layout="6D+2P", drive_ids=drives)
    clock.advance(10.0)

    # 2. Create Basic LDEV on PG 1-2
    txn.execute_create_ldev(ldev_id=0x0200, size_bytes=50 * 1024 * 1024 * 1024, parity_group_id="1-2", is_formatted=True)
    clock.advance(5.0)

    # 3. Create Pool 5 and expand with LDEV 0x0200
    txn.execute_create_pool(pool_id=5, pool_name="DET_POOL", pool_type=PoolType.DP)
    txn.execute_expand_pool(pool_id=5, pool_vol_ldev_ids=[0x0200])
    clock.advance(5.0)

    # 4. Create DP-VOL LDEV 0x0201 on Pool 5
    txn.execute_create_ldev(ldev_id=0x0201, size_bytes=10 * 1024 * 1024 * 1024, pool_id=5, is_formatted=False)
    txn.execute_format_ldev(ldev_id=0x0201, is_quick_format=True)
    clock.advance(10.0)

    return state


def test_deterministic_replay_storage_workload():
    """Verifies that executing identical storage workloads yields identical canonical states."""
    run_a_state = run_workload()
    run_b_state = run_workload()

    # Compare storage hierarchy and hardware state
    assert run_a_state.storage.to_dict() == run_b_state.storage.to_dict()
    assert run_a_state.hardware.to_dict() == run_b_state.hardware.to_dict()
    assert len(run_a_state.events) == len(run_b_state.events)
