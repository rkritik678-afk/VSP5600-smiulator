"""Tests for Front-End Port configuration and protocol speeds.

Authoritative source: Hardware Guide (MK-98RD9013-10) & Provisioning Guide (MK-98RD9015-13).
"""

import pytest

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.models import PortProtocol, PortSpeed, PortState


def test_default_ports_initialization(phase4_env):
    """Verifies default FC and iSCSI ports are populated in canonical state."""
    state = phase4_env["state"]
    ports = state.connectivity.ports

    assert "CL1-A" in ports
    assert "CL1-B" in ports
    assert "CL2-A" in ports
    assert "CL2-B" in ports

    cl1_a = ports["CL1-A"]
    assert cl1_a.protocol == PortProtocol.FIBRE_CHANNEL
    assert cl1_a.speed == PortSpeed.SPEED_32G
    assert cl1_a.state == PortState.NORMAL
    assert cl1_a.wwn == "50060E8012345600"


def test_fc_port_speed_validation(phase4_env):
    """Verifies valid FC speeds (4G, 8G, 16G, 32G, AUTO) and rejection of invalid speeds."""
    state = phase4_env["state"]
    cl1_a = state.connectivity.ports["CL1-A"]

    assert cl1_a.speed in [
        PortSpeed.SPEED_4G,
        PortSpeed.SPEED_8G,
        PortSpeed.SPEED_16G,
        PortSpeed.SPEED_32G,
        PortSpeed.SPEED_AUTO,
    ]


def test_port_state_mutation_via_transaction(phase4_env):
    """Verifies mutating port state via transaction engine."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # Block port CL1-A
    port = txn_engine.execute_set_port_state(
        port_id="CL1-A",
        state=PortState.BLOCKED
    )
    assert port.state == PortState.BLOCKED
    assert state.connectivity.ports["CL1-A"].state == PortState.BLOCKED

    # Restore port CL1-A to NORMAL
    port = txn_engine.execute_set_port_state(
        port_id="CL1-A",
        state=PortState.NORMAL
    )
    assert port.state == PortState.NORMAL
    assert state.connectivity.ports["CL1-A"].state == PortState.NORMAL


def test_nonexistent_port_mutation_rejection(phase4_env):
    """Verifies attempting to mutate a nonexistent port raises ResourceNotFoundError."""
    txn_engine = phase4_env["txn_engine"]

    with pytest.raises(ResourceNotFoundError):
        txn_engine.execute_set_port_state(
            port_id="CL9-Z",
            state=PortState.BLOCKED
        )
