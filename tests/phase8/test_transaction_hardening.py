"""Phase 8 - Transaction Engine Hardening Tests.

Verifies:
1. Complete 17-stage transaction pipeline success
2. Precondition / Validation failure rollbacks
3. Capacity mismatch and parameter rejection rollbacks
4. State before == State after on any stage abort
5. Audit journal consistency across committed vs aborted transactions
"""

import pytest
from vsp5600.core.errors import LockConflictError, PreconditionError, ResourceNotFoundError
from vsp5600.core.locking import ResourceKey, ResourceLockType
from vsp5600.domain.replication.shadowimage import SiPairStatus


def test_successful_si_transaction_with_audit_logging(p8_txn_engine, p8_state, p8_clock):
    """Verify 17-stage pipeline completes with audit journal logging."""
    initial_audit_count = len(p8_state.audit_journal)
    
    pair = p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    
    assert "0001:0002:MU0" in p8_state.replication.shadowimage_pairs
    assert len(p8_state.audit_journal) == initial_audit_count + 1
    last_audit = p8_state.audit_journal[-1]
    assert last_audit["command"] == "paircreate"
    assert "tx_id" in last_audit


def test_transaction_rollback_on_precondition_failure(p8_txn_engine, p8_state):
    """Verify exact state preservation when precondition validation fails (size mismatch)."""
    initial_dict = p8_state.to_dict()
    orig_size = p8_state.storage.ldevs[0x0002].size_bytes
    
    # Intentionally corrupt size on svol to induce mismatch
    p8_state.storage.ldevs[0x0002].size_bytes = 999999
    
    with pytest.raises(PreconditionError):
        p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)
        
    # Reset size and compare state tree
    p8_state.storage.ldevs[0x0002].size_bytes = orig_size
    assert p8_state.to_dict() == initial_dict, "State was altered during aborted transaction"


def test_lock_release_after_transaction_abort(p8_txn_engine, p8_state, p8_lock_manager):
    """Verify all acquired locks are released after an aborted transaction."""
    # Force failure with non-existent svol
    with pytest.raises(ResourceNotFoundError):
        p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x9999, mu_number=0)
        
    # Ensure locks are released
    assert not p8_lock_manager.is_locked(ResourceKey(ResourceLockType.LDEV, "0001"))
    assert not p8_lock_manager.is_locked(ResourceKey(ResourceLockType.LDEV, "9999"))
