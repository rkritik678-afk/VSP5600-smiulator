"""Tests for Phase 4 Structural and Connectivity Invariants.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-145).
"""

import re
import pytest

from vsp5600.domain.connectivity.models import PortProtocol, PortSpeed, PortState


def test_host_group_port_containment_invariant(phase4_env):
    """Invariant: Every Host Group must reference an existing front-end port."""
    state = phase4_env["state"]
    for hg_key, hg in state.connectivity.host_groups.items():
        assert hg.port_id in state.connectivity.ports
        assert hg.host_group_id in state.connectivity.ports[hg.port_id].host_group_ids


def test_lun_mapping_ldev_containment_invariant(phase4_env):
    """Invariant: Every mapped LDEV in any Host Group must exist in canonical storage hierarchy."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    txn_engine.execute_add_lun_mapping(port_id="CL1-A", host_group_id=0, lun_id=0, ldev_id=1)
    txn_engine.execute_add_lun_mapping(port_id="CL1-A", host_group_id=0, lun_id=1, ldev_id=2)

    for hg_key, hg in state.connectivity.host_groups.items():
        for lun_id, mapping in hg.lun_mappings.items():
            assert mapping.ldev_id in state.storage.ldevs


def test_wwn_normalization_invariant(phase4_env):
    """Invariant: All registered initiators must follow canonical normalized 16-hex or IQN structure."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    txn_engine.execute_register_initiator(port_id="CL1-A", host_group_id=0, initiator_id="50:06:0e:80:aa:11:22:33")

    for init_id in state.connectivity.initiators:
        if not init_id.startswith("iqn."):
            assert re.match(r"^[0-9A-F]{16}$", init_id) is not None


def test_port_protocol_and_speed_invariants(phase4_env):
    """Invariant: All ports must have valid protocol, speed, and state enums."""
    state = phase4_env["state"]
    for port_id, port in state.connectivity.ports.items():
        assert isinstance(port.protocol, PortProtocol)
        assert isinstance(port.speed, PortSpeed)
        assert isinstance(port.state, PortState)
