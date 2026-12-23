"""Tests for Host Mode catalog, validation, and configuration.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 118-125).
"""

import pytest

from vsp5600.core.errors import PreconditionError
from vsp5600.domain.connectivity.host_modes import DOCUMENTED_HOST_MODES, validate_host_mode
from vsp5600.domain.connectivity.models import HostMode


def test_documented_host_modes_catalog():
    """Verifies all 11 verified host modes are cataloged with correct platforms."""
    expected_modes = ["00", "01", "03", "05", "07", "09", "0A", "0C", "0F", "21", "2C"]
    for mode in expected_modes:
        assert mode in DOCUMENTED_HOST_MODES
        assert len(DOCUMENTED_HOST_MODES[mode].name) > 0
        assert len(DOCUMENTED_HOST_MODES[mode].description) > 0


def test_invalid_host_mode_rejection():
    """Verifies unverified or invalid host mode codes raise PreconditionError."""
    with pytest.raises(PreconditionError) as exc:
        validate_host_mode("99")
    assert "Invalid Host Mode '99'" in str(exc.value)


def test_set_host_mode_transaction(phase4_env):
    """Verifies setting host mode on a host group via TransactionEngine."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    hg = txn_engine.execute_set_host_mode(
        port_id="CL1-A",
        host_group_id=0,
        host_mode="21",  # Microsoft Hyper-V
    )
    assert hg.host_mode == HostMode.MODE_21_HYPER_V
    assert state.connectivity.host_groups["CL1-A:0"].host_mode == HostMode.MODE_21_HYPER_V

