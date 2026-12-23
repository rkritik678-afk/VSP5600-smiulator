"""Tests for Phase 5 Replication Invariants and Namespace Boundaries.

Authoritative source: User Guides for SI/TI/TC/UR/GAD.
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.replication.common.limits import validate_ctg_id, validate_remote_path_group_limits
from vsp5600.domain.replication.common.models import ReplicationType


def test_nonexistent_ldev_rejection(phase5_env):
    """Invariant: Replication operations cannot reference nonexistent LDEVs."""
    txn = phase5_env["txn_engine"]

    with pytest.raises(ResourceNotFoundError):
        txn.execute_si_paircreate(pvol_id=9999, svol_id=2, mu_number=0)

    with pytest.raises(ResourceNotFoundError):
        txn.execute_create_tc_pair(
            local_ldev_id=9999,
            remote_serial=560002,
            remote_ldev_id=1,
            path_group_id=0
        )


def test_capacity_match_invariant(phase5_env):
    """Invariant: Block-level replication requires identical capacity between P-VOL and S-VOL."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    # Mutate LDEV 0x0002 to 20 GB
    state.storage.ldevs[2].size_bytes = 20 * 1024 * 1024 * 1024

    with pytest.raises(PreconditionError) as exc:
        txn.execute_si_paircreate(
            pvol_id=1,  # 10 GB
            svol_id=2,  # 20 GB
            mu_number=0
        )
    assert "mismatch" in str(exc.value)


def test_ctg_namespace_invariants():
    """Invariant: CTG namespaces remain strictly product-specific."""
    # SI allows 0..127
    validate_ctg_id(127, ReplicationType.SHADOWIMAGE)
    with pytest.raises(PreconditionError):
        validate_ctg_id(128, ReplicationType.SHADOWIMAGE)

    # TI allows 0..2047
    validate_ctg_id(2047, ReplicationType.THIN_IMAGE)
    with pytest.raises(PreconditionError):
        validate_ctg_id(2048, ReplicationType.THIN_IMAGE)

    # TC/UR allows 0..255
    validate_ctg_id(255, ReplicationType.TRUECOPY)
    with pytest.raises(PreconditionError):
        validate_ctg_id(256, ReplicationType.TRUECOPY)

    # GAD allows 0..1023
    validate_ctg_id(1023, ReplicationType.GLOBAL_ACTIVE_DEVICE)
    with pytest.raises(PreconditionError):
        validate_ctg_id(1024, ReplicationType.GLOBAL_ACTIVE_DEVICE)


def test_quorum_id_boundary_invariant(phase5_env):
    """Invariant: Quorum IDs must remain within 0..31."""
    txn = phase5_env["txn_engine"]

    # 31 is valid
    q = txn.execute_create_gad_quorum(quorum_id=31, remote_serial=560002)
    assert q.quorum_id == 31

    # 32 is out of range
    with pytest.raises(PreconditionError):
        txn.execute_create_gad_quorum(quorum_id=32, remote_serial=560002)
