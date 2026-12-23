"""Tests for Deterministic Execution of Connectivity & Host Operations.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-145).
"""

import pytest

from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.host.simulator import HostVisibilityEngine


def _run_workload(env):
    txn = env["txn_engine"]
    state = env["state"]

    # 1. Create Host Group
    txn.execute_create_host_group(
        port_id="CL1-B",
        host_group_id=1,
        name="DB_Cluster",
        host_mode="09",  # Linux
        host_mode_options=[40, 54],
    )

    # 2. Register Initiators
    txn.execute_register_initiator(
        port_id="CL1-B",
        host_group_id=1,
        initiator_id="50:06:0e:80:11:22:33:44",
        host_id="HOST_01",
    )

    # 3. Add LUN Mappings
    txn.execute_add_lun_mapping(
        port_id="CL1-B",
        host_group_id=1,
        lun_id=0,
        ldev_id=1,
    )
    txn.execute_add_lun_mapping(
        port_id="CL1-B",
        host_group_id=1,
        lun_id=1,
        ldev_id=2,
    )


def test_connectivity_deterministic_replay(phase4_env):
    """Verifies that two parallel state engines executing identical workloads produce identical state."""
    clock1 = SimulationClock(start_time=1700000000.0)
    state1 = CanonicalStateTree.create_default()
    lock1 = ResourceLockManager()
    txn1 = TransactionEngine(state1, clock1, lock1)
    env1 = {"state": state1, "txn_engine": txn1}

    clock2 = SimulationClock(start_time=1700000000.0)
    state2 = CanonicalStateTree.create_default()
    lock2 = ResourceLockManager()
    txn2 = TransactionEngine(state2, clock2, lock2)
    env2 = {"state": state2, "txn_engine": txn2}

    _run_workload(env1)
    _run_workload(env2)

    # Verify discovery output is identical
    devs1 = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state1.connectivity,
        storage=state1.storage,
        host_env=state1.host,
    )
    devs2 = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state2.connectivity,
        storage=state2.storage,
        host_env=state2.host,
    )

    assert len(devs1) == len(devs2)
    for lun_id in devs1:
        assert lun_id in devs2
        assert devs1[lun_id].ldev_id == devs2[lun_id].ldev_id
        assert devs1[lun_id].multipath_state == devs2[lun_id].multipath_state
        assert devs1[lun_id].total_path_count == devs2[lun_id].total_path_count
        assert devs1[lun_id].active_path_count == devs2[lun_id].active_path_count
