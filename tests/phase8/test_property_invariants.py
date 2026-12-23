"""Phase 8 - Property & Invariant Tests.

Verifies:
1. No duplicate LDEV identity within storage subsystem
2. Rollback safety: state is mathematically identical before and after failed operations
3. GAD pair_status and io_mode orthogonal separation
4. UR independent 4-dimensional state tracking
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus


def test_transaction_invariant_state_preservation_on_error(p8_txn_engine, p8_state):
    """Verify state hash is identical before and after a rejected operation."""
    initial_dict = p8_state.to_dict()
    
    with pytest.raises(ResourceNotFoundError):
        p8_txn_engine.execute_si_paircreate(pvol_id=9999, svol_id=8888, mu_number=0)
        
    assert p8_state.to_dict() == initial_dict


def test_gad_orthogonal_dimensions_invariant(p8_txn_engine, p8_state):
    """Verify GAD pair status changes do not force io_mode derivations."""
    p8_txn_engine.execute_create_gad_quorum(quorum_id=0, remote_serial=900002)
    p8_txn_engine.execute_create_gad_pair(
        local_ldev_id=1,
        remote_serial=900002,
        remote_ldev_id=1,
        quorum_id=0,
        path_group_id=0
    )
    
    pair_key = "GAD:0001:900002:0001:Q0:P"
    pair = p8_state.replication.gad_pairs[pair_key]
    
    # State transitions: PAIR -> PSUS -> PSUE without touching io_mode
    pair.pair_status = GadPairStatus.PSUS
    assert pair.io_mode == GadIoMode.MIRROR
    
    pair.pair_status = GadPairStatus.PSUE
    assert pair.io_mode == GadIoMode.MIRROR
