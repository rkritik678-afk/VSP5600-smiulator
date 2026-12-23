"""Tests for LUN Mapping lifecycle, limits, and LUN ID vs LDEV ID distinction.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 112).
"""

import pytest

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.storage.models import LdevStatus


def test_lun_mapping_creation_success(phase4_env):
    """Verifies mapping an LDEV to a LUN ID within a Host Group."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # Map LDEV 0x0001 to LUN 0 in CL1-A:0
    mapping = txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=0,
        ldev_id=1,
    )
    assert mapping.lun_id == 0
    assert mapping.ldev_id == 1

    hg = state.connectivity.host_groups["CL1-A:0"]
    assert 0 in hg.lun_mappings
    assert hg.lun_mappings[0].ldev_id == 1
    assert hg.lun_mappings[0].lun_id == 0


def test_lun_mapping_distinguishes_lun_and_ldev_id(phase4_env):
    """Verifies that LUN ID and LDEV ID are independent concepts (e.g. LUN 15 -> LDEV 2)."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # Map LDEV 0x0002 to LUN 15 in CL1-A:0
    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=15,
        ldev_id=2,
    )
    hg = state.connectivity.host_groups["CL1-A:0"]
    mapping = hg.lun_mappings[15]
    assert mapping.lun_id == 15
    assert mapping.ldev_id == 2


def test_duplicate_lun_id_rejection(phase4_env):
    """Verifies that attempting to map an already used LUN ID raises PreconditionError."""
    txn_engine = phase4_env["txn_engine"]

    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=0,
        ldev_id=1,
    )

    with pytest.raises(PreconditionError) as exc:
        txn_engine.execute_add_lun_mapping(
            port_id="CL1-A",
            host_group_id=0,
            lun_id=0,  # duplicate LUN ID
            ldev_id=2,
        )
    assert "already mapped" in str(exc.value)


def test_duplicate_ldev_in_same_hg_rejection(phase4_env):
    """Verifies that mapping the same LDEV under two different LUN IDs in the same HG is rejected."""
    txn_engine = phase4_env["txn_engine"]

    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=0,
        ldev_id=1,
    )

    with pytest.raises(PreconditionError) as exc:
        txn_engine.execute_add_lun_mapping(
            port_id="CL1-A",
            host_group_id=0,
            lun_id=1,  # different LUN
            ldev_id=1,  # same LDEV
        )
    assert "already mapped to LUN 0" in str(exc.value)


def test_nonexistent_ldev_mapping_rejection(phase4_env):
    """Verifies mapping a nonexistent LDEV raises ResourceNotFoundError."""
    txn_engine = phase4_env["txn_engine"]

    with pytest.raises(ResourceNotFoundError):
        txn_engine.execute_add_lun_mapping(
            port_id="CL1-A",
            host_group_id=0,
            lun_id=5,
            ldev_id=9999,  # Nonexistent LDEV
        )


def test_unmapping_lun_success(phase4_env):
    """Verifies removing a LUN mapping."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=7,
        ldev_id=1,
    )
    assert 7 in state.connectivity.host_groups["CL1-A:0"].lun_mappings

    txn_engine.execute_delete_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=7,
    )
    assert 7 not in state.connectivity.host_groups["CL1-A:0"].lun_mappings

