"""Tests for Transaction Engine integration, locking, and audit integrity for Phase 4.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-145).
"""

import pytest

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.models import HostMode


def test_transaction_locking_and_audit_on_hg_creation(phase4_env):
    """Verifies that creating a host group generates audit entries and event logs."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    initial_audit_count = len(state.audit_journal)
    initial_event_count = len(state.events)

    hg = txn_engine.execute_create_host_group(
        port_id="CL2-A",
        host_group_id=10,
        name="Secure_Group",
        host_mode="0F",  # Windows
        caller_interface="REST",
        session_id="admin_sec_01",
    )

    assert len(state.audit_journal) == initial_audit_count + 1
    audit_entry = state.audit_journal[-1]
    assert audit_entry["interface"] == "REST"
    assert audit_entry["session_id"] == "admin_sec_01"
    assert audit_entry["command"] == "create_host_group"
    assert audit_entry["status"] == "SUCCESS"

    assert len(state.events) == initial_event_count + 1
    event_entry = state.events[-1]
    assert event_entry["event_type"] == "HOST_GROUP_CREATED"
    assert event_entry["port_id"] == "CL2-A"
    assert event_entry["host_group_id"] == 10


def test_transaction_atomic_rollback_on_failed_lun_mapping(phase4_env):
    """Verifies state is unmodified when invalid LUN mapping fails."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # First add a valid mapping
    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=0,
        lun_id=1,
        ldev_id=1,
    )
    assert 1 in state.connectivity.host_groups["CL1-A:0"].lun_mappings

    initial_mappings = dict(state.connectivity.host_groups["CL1-A:0"].lun_mappings)

    # Attempt to map to nonexistent LDEV
    with pytest.raises(ResourceNotFoundError):
        txn_engine.execute_add_lun_mapping(
            port_id="CL1-A",
            host_group_id=0,
            lun_id=2,
            ldev_id=9999,
        )

    # State must be completely untouched
    assert state.connectivity.host_groups["CL1-A:0"].lun_mappings == initial_mappings
