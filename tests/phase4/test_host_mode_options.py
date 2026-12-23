"""Tests for Host Mode Options (HMO) catalog, validation, and configuration.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 126-138).
"""

import pytest

from vsp5600.core.errors import PreconditionError
from vsp5600.domain.connectivity.host_modes import (
    DOCUMENTED_HOST_MODE_OPTIONS,
    validate_host_mode_option,
)


def test_documented_hmo_catalog():
    """Verifies all 19 verified HMOs are cataloged with documented effects."""
    expected_hmos = [2, 6, 7, 12, 13, 15, 22, 25, 40, 54, 63, 68, 73, 80, 88, 110, 114, 122, 131]
    for hmo in expected_hmos:
        assert hmo in DOCUMENTED_HOST_MODE_OPTIONS
        assert len(DOCUMENTED_HOST_MODE_OPTIONS[hmo].name) > 0
        assert len(DOCUMENTED_HOST_MODE_OPTIONS[hmo].description) > 0


def test_invalid_hmo_rejection():
    """Verifies unverified or unsupported HMOs are rejected."""
    from vsp5600.domain.connectivity.models import HostMode

    with pytest.raises(PreconditionError) as exc:
        validate_host_mode_option(999, HostMode.MODE_00_STANDARD)
    assert "Invalid or undocumented Host Mode Option ID: 999" in str(exc.value)


def test_set_hmo_transaction(phase4_env):
    """Verifies adding and removing HMOs on a host group via TransactionEngine."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # Enable HMO 54 (VAAI Support)
    hg1 = txn_engine.execute_set_host_mode_option(
        port_id="CL1-A",
        host_group_id=0,
        hmo_id=54,
        enabled=True,
    )
    assert 54 in hg1.host_mode_options
    assert 54 in state.connectivity.host_groups["CL1-A:0"].host_mode_options

    # Disable HMO 54
    hg2 = txn_engine.execute_set_host_mode_option(
        port_id="CL1-A",
        host_group_id=0,
        hmo_id=54,
        enabled=False,
    )
    assert 54 not in hg2.host_mode_options
    assert 54 not in state.connectivity.host_groups["CL1-A:0"].host_mode_options

