"""17-Stage Transaction Engine Pipeline Verification Tests."""

import pytest
from vsp5600.core.errors import LockConflictError, PreconditionError, ResourceNotFoundError
from vsp5600.core.locking import ResourceKey, ResourceLockType


def test_transaction_pipeline_atomic_rollback_on_precondition_failure(phase2_env):
    """Verifies that if precondition validation fails, no state is mutated and locks are released."""
    txn = phase2_env["txn_engine"]
    state = phase2_env["state"]
    lock_mgr = phase2_env["lock_mgr"]

    # Initial state has 0 pairs
    assert len(state.replication.shadowimage_pairs) == 0

    # Set up capacity mismatch to trigger failure at Stage 5
    state.storage.ldevs[0x0002].size_bytes = 999999

    with pytest.raises(PreconditionError):
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    # Verify state is untouched
    assert len(state.replication.shadowimage_pairs) == 0

    # Verify all locks are released
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.LDEV, "0001"))
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.LDEV, "0002"))


def test_transaction_pipeline_lock_release_on_completion(phase2_env):
    """Verifies that after successful transaction completion, locks are released (Stage 16)."""
    txn = phase2_env["txn_engine"]
    lock_mgr = phase2_env["lock_mgr"]

    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    # Locks should not remain held after transaction completes
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.LDEV, "0001"))
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.LDEV, "0002"))
    assert not lock_mgr.is_locked(ResourceKey(ResourceLockType.PAIR, "0001:0002:MU0"))


def test_transaction_pipeline_audit_journaling(phase2_env):
    """Verifies that successful transactions record deterministic audit journal entries (Stage 15)."""
    txn = phase2_env["txn_engine"]
    state = phase2_env["state"]

    initial_audit_count = len(state.audit_journal)
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    assert len(state.audit_journal) == initial_audit_count + 1
    last_entry = state.audit_journal[-1]
    assert last_entry["command"] == "paircreate"
    assert last_entry["pair_id"] == "0001:0002:MU0"
    assert "tx_id" in last_entry
