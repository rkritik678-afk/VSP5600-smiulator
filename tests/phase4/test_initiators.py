"""Tests for Host Initiator (HBA/WWN) registration and normalization.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 115).
"""

import pytest

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.validation import normalize_wwn


def test_wwn_normalization():
    """Verifies WWN normalization across colon, hyphen, and unformatted hex."""
    wwn1 = "50:06:0e:80:12:34:56:00"
    wwn2 = "50-06-0e-80-12-34-56-00"
    wwn3 = "50060e8012345600"

    norm1 = normalize_wwn(wwn1)
    norm2 = normalize_wwn(wwn2)
    norm3 = normalize_wwn(wwn3)

    assert norm1 == "50060E8012345600"
    assert norm2 == "50060E8012345600"
    assert norm3 == "50060E8012345600"


def test_invalid_wwn_rejection():
    """Verifies invalid WWN string formats raise PreconditionError."""
    with pytest.raises(PreconditionError):
        normalize_wwn("INVALID_WWN")

    with pytest.raises(PreconditionError):
        normalize_wwn("50:06:0e:80")  # too short


def test_initiator_registration_lifecycle(phase4_env):
    """Verifies registering and deregistering an initiator in a host group."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # Register initiator
    init = txn_engine.execute_register_initiator(
        port_id="CL1-A",
        host_group_id=0,
        initiator_id="50:06:0e:80:aa:bb:cc:dd",
    )
    norm_wwn = "50060E80AABBCCDD"
    assert init.initiator_id == norm_wwn
    assert norm_wwn in state.connectivity.host_groups["CL1-A:0"].registered_initiators

    # Duplicate registration rejection
    with pytest.raises(PreconditionError):
        txn_engine.execute_register_initiator(
            port_id="CL1-A",
            host_group_id=0,
            initiator_id=norm_wwn,
        )

    # Deregister initiator
    txn_engine.execute_deregister_initiator(
        port_id="CL1-A",
        host_group_id=0,
        initiator_id=norm_wwn,
    )
    assert norm_wwn not in state.connectivity.host_groups["CL1-A:0"].registered_initiators

