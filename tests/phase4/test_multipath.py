"""Tests for Multipath Aggregate State derivation.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-145).
"""

import pytest

from vsp5600.domain.connectivity.models import PathState, PortState
from vsp5600.domain.host.models import MultipathAggregateState
from vsp5600.domain.host.simulator import HostVisibilityEngine


def test_multipath_dual_path_fully_available(phase4_env):
    """Verifies dual-port mapping yields FULLY_AVAILABLE multipath state with 2 active paths."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    init_1 = state.host.hosts["HOST_01"].initiator_ids[0]
    init_2 = state.host.hosts["HOST_01"].initiator_ids[1]

    # Register init_1 on CL1-A:0 and init_2 on CL2-A:0
    txn_engine.execute_register_initiator(port_id="CL1-A", host_group_id=0, initiator_id=init_1)
    txn_engine.execute_register_initiator(port_id="CL2-A", host_group_id=0, initiator_id=init_2)

    # Map LDEV 0x0001 to LUN 0 on both CL1-A:0 and CL2-A:0
    txn_engine.execute_add_lun_mapping(port_id="CL1-A", host_group_id=0, lun_id=0, ldev_id=1)
    txn_engine.execute_add_lun_mapping(port_id="CL2-A", host_group_id=0, lun_id=0, ldev_id=1)

    devices = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state.connectivity,
        storage=state.storage,
        host_env=state.host
    )

    assert 0 in devices
    dev = devices[0]
    assert dev.total_path_count == 2
    assert dev.active_path_count == 2
    assert dev.multipath_state == MultipathAggregateState.FULLY_AVAILABLE


def test_multipath_degraded_on_single_port_failure(phase4_env):
    """Verifies dual-path LUN becomes DEGRADED when one port is blocked."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    init_1 = state.host.hosts["HOST_01"].initiator_ids[0]
    init_2 = state.host.hosts["HOST_01"].initiator_ids[1]

    txn_engine.execute_register_initiator(port_id="CL1-A", host_group_id=0, initiator_id=init_1)
    txn_engine.execute_register_initiator(port_id="CL2-A", host_group_id=0, initiator_id=init_2)

    txn_engine.execute_add_lun_mapping(port_id="CL1-A", host_group_id=0, lun_id=0, ldev_id=1)
    txn_engine.execute_add_lun_mapping(port_id="CL2-A", host_group_id=0, lun_id=0, ldev_id=1)

    # Block CL1-A
    txn_engine.execute_set_port_state(port_id="CL1-A", state=PortState.BLOCKED)

    devices = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state.connectivity,
        storage=state.storage,
        host_env=state.host
    )

    dev = devices[0]
    assert dev.total_path_count == 2
    assert dev.active_path_count == 1
    assert dev.multipath_state == MultipathAggregateState.DEGRADED


def test_multipath_unavailable_on_all_ports_failure(phase4_env):
    """Verifies dual-path LUN becomes UNAVAILABLE when all ports are blocked."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    init_1 = state.host.hosts["HOST_01"].initiator_ids[0]
    init_2 = state.host.hosts["HOST_01"].initiator_ids[1]

    txn_engine.execute_register_initiator(port_id="CL1-A", host_group_id=0, initiator_id=init_1)
    txn_engine.execute_register_initiator(port_id="CL2-A", host_group_id=0, initiator_id=init_2)

    txn_engine.execute_add_lun_mapping(port_id="CL1-A", host_group_id=0, lun_id=0, ldev_id=1)
    txn_engine.execute_add_lun_mapping(port_id="CL2-A", host_group_id=0, lun_id=0, ldev_id=1)

    # Block both ports
    txn_engine.execute_set_port_state(port_id="CL1-A", state=PortState.BLOCKED)
    txn_engine.execute_set_port_state(port_id="CL2-A", state=PortState.BLOCKED)

    devices = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state.connectivity,
        storage=state.storage,
        host_env=state.host
    )

    dev = devices[0]
    assert dev.total_path_count == 2
    assert dev.active_path_count == 0
    assert dev.multipath_state == MultipathAggregateState.UNAVAILABLE
