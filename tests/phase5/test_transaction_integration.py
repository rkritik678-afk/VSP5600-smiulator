"""Tests for Transaction Engine integration, locking, and audit integrity for Phase 5.

Authoritative source: Architecture Specification.
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.core.locking import ResourceKey, ResourceLockType


def test_transaction_atomic_rollback_on_failed_gad_paircreate(phase5_env):
    """Verifies that attempting to create a GAD pair with a nonexistent quorum fails and rolls back cleanly."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    lock_mgr = phase5_env["lock_mgr"]

    initial_pairs = dict(state.replication.gad_pairs)

    with pytest.raises(ResourceNotFoundError):
        txn.execute_create_gad_pair(
            local_ldev_id=1,
            remote_serial=560002,
            remote_ldev_id=1,
            quorum_id=99,  # Nonexistent Quorum
            path_group_id=0
        )

    # State must be completely untouched
    assert state.replication.gad_pairs == initial_pairs

    # Verify locks are not held
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.LDEV, "0001"))


def test_transaction_audit_and_event_generation_on_tc_paircreate(phase5_env):
    """Verifies that creating a TrueCopy pair logs audit entries and fires events."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    initial_audit_count = len(state.audit_journal)
    initial_event_count = len(state.events)

    txn.execute_create_tc_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        path_group_id=0,
        caller_interface="REST",
        session_id="rest_admin_01"
    )

    assert len(state.audit_journal) == initial_audit_count + 1
    audit = state.audit_journal[-1]
    assert audit["interface"] == "REST"
    assert audit["session_id"] == "rest_admin_01"
    assert audit["command"] == "create_tc_pair"
    assert audit["status"] == "SUCCESS"

    assert len(state.events) == initial_event_count + 1
    event = state.events[-1]
    assert event["event_type"] == "TC_PAIR_CREATED"
    assert event["local_ldev"] == 1
