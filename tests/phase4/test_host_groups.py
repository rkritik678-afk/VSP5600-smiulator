"""Tests for Host Group lifecycle, limits, and validation.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 111).
"""

import pytest

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.models import HostMode


def test_create_host_group_success(phase4_env):
    """Verifies creating a Host Group on a port with host mode."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    hg = txn_engine.execute_create_host_group(
        port_id="CL1-A",
        host_group_id=1,
        name="Linux_ESXi_Cluster",
        host_mode="00",
        host_mode_options=[40, 54, 114],
    )

    assert hg.name == "Linux_ESXi_Cluster"
    hg_key = "CL1-A:1"
    assert hg_key in state.connectivity.host_groups
    hg_state = state.connectivity.host_groups[hg_key]
    assert hg_state.name == "Linux_ESXi_Cluster"
    assert hg_state.host_mode == HostMode.MODE_00_STANDARD
    assert hg_state.host_mode_options == [40, 54, 114]
    assert 1 in state.connectivity.ports["CL1-A"].host_group_ids


def test_create_duplicate_host_group_rejection(phase4_env):
    """Verifies that creating a duplicate Host Group ID on the same port fails."""
    txn_engine = phase4_env["txn_engine"]

    # HG 0 on CL1-A already exists (default HG 0 exists)
    with pytest.raises(PreconditionError) as exc:
        txn_engine.execute_create_host_group(
            port_id="CL1-A",
            host_group_id=0,
            name="Duplicate_HG",
        )
    assert "already exists" in str(exc.value)


def test_host_group_id_out_of_range_rejection(phase4_env):
    """Verifies that host group ID outside 0..254 is rejected."""
    txn_engine = phase4_env["txn_engine"]

    with pytest.raises(PreconditionError):
        txn_engine.execute_create_host_group(
            port_id="CL1-A",
            host_group_id=255,  # Valid range is 0..254 (max 255 total)
            name="OutOfRange_HG",
        )


def test_delete_host_group_success(phase4_env):
    """Verifies deleting an empty Host Group."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    txn_engine.execute_create_host_group(
        port_id="CL1-A",
        host_group_id=5,
        name="Temp_HG",
    )
    assert "CL1-A:5" in state.connectivity.host_groups

    txn_engine.execute_delete_host_group(
        port_id="CL1-A",
        host_group_id=5,
    )
    assert "CL1-A:5" not in state.connectivity.host_groups
    assert 5 not in state.connectivity.ports["CL1-A"].host_group_ids


def test_delete_host_group_with_initiators_or_mappings_rejection(phase4_env):
    """Verifies that deleting a Host Group containing mapped LUNs or registered initiators is rejected."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    txn_engine.execute_create_host_group(
        port_id="CL1-A",
        host_group_id=10,
        name="Active_HG",
    )
    txn_engine.execute_register_initiator(
        port_id="CL1-A",
        host_group_id=10,
        initiator_id="50:06:0e:80:12:34:56:01",
    )

    with pytest.raises(PreconditionError) as exc:
        txn_engine.execute_delete_host_group(
            port_id="CL1-A",
            host_group_id=10,
        )
    assert "registered initiators" in str(exc.value)

