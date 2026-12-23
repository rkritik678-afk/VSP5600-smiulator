"""Tests for Host-side Storage Discovery and Visibility Engine.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-140).
"""

import pytest

from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.host.models import MultipathAggregateState
from vsp5600.domain.host.simulator import HostVisibilityEngine


def test_host_discovery_empty(phase4_env):
    """Verifies host with no mapped LUNs discovers 0 devices."""
    state = phase4_env["state"]
    devices = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state.connectivity,
        storage=state.storage,
        host_env=state.host
    )
    assert len(devices) == 0


def test_host_discovery_single_lun_mapped(phase4_env):
    """Verifies host discovers mapped LUN across registered initiator."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # Register HOST_01's initiator in CL1-A:0
    init_wwn = state.host.hosts["HOST_01"].initiator_ids[0]
    txn_engine.execute_register_initiator(
        port_id="CL1-A",
        host_group_id=0,
        initiator_id=init_wwn,
    )

    # Map LDEV 0x0001 to LUN 0
    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=0,
        ldev_id=1,
    )

    devices = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state.connectivity,
        storage=state.storage,
        host_env=state.host
    )

    assert 0 in devices
    dev = devices[0]
    assert dev.lun_id == 0
    assert dev.ldev_id == 1
    assert len(dev.paths) == 1
    assert dev.paths[0].port_id == "CL1-A"
    assert dev.multipath_state == MultipathAggregateState.FULLY_AVAILABLE


def test_host_discovery_unmapped_lun_removed(phase4_env):
    """Verifies unmapping a LUN removes it from host visibility."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    init_wwn = state.host.hosts["HOST_01"].initiator_ids[0]
    txn_engine.execute_register_initiator(
        port_id="CL1-A",
        host_group_id=0,
        initiator_id=init_wwn,
    )
    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=3,
        ldev_id=1,
    )

    devices_before = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state.connectivity,
        storage=state.storage,
        host_env=state.host
    )
    assert 3 in devices_before

    txn_engine.execute_delete_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=3,
    )

    devices_after = HostVisibilityEngine.discover_visible_devices(
        host_id="HOST_01",
        connectivity=state.connectivity,
        storage=state.storage,
        host_env=state.host
    )
    assert 3 not in devices_after
