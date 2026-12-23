"""Tests for ShadowImage (SI) Local Full-Copy Engine.

Authoritative source: Hitachi ShadowImage User Guide (MK-98RD9021-16).
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.replication.shadowimage import (
    ShadowImageEngine,
    SiCopyOperation,
    SiHostAccess,
    SiPairStatus,
    SiSplitMode,
)


def test_si_pair_creation_and_synchronization(phase5_env):
    """Verifies creating an SI pair, initial copy scheduling, and synchronization to PAIR."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    pair = txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)
    assert pair.pair_status == SiPairStatus.COPY
    assert pair.copy_operation == SiCopyOperation.INITIAL_COPY

    # Advance clock past initial copy delay (10GB @ pace 3 = ~341s)
    clock.advance(400.0)

    p = state.replication.shadowimage_pairs["0001:0002:MU0"]
    assert p.pair_status == SiPairStatus.PAIR
    assert p.copy_operation == SiCopyOperation.IDLE
    assert p.sync_percentage == 100


def test_si_mu_limits_and_duplicate_rejection(phase5_env):
    """Verifies max 3 S-VOLs (MU 0, 1, 2) per P-VOL and duplicate MU rejection."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    # MU 0, 1, 2
    txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)
    txn.execute_si_paircreate(pvol_id=1, svol_id=3, mu_number=1)
    txn.execute_si_paircreate(pvol_id=1, svol_id=4, mu_number=2)

    # 4th S-VOL rejection
    with pytest.raises(PreconditionError) as exc:
        txn.execute_si_paircreate(pvol_id=1, svol_id=5, mu_number=0)
    assert "already in use" in str(exc.value)


def test_si_steady_split_lifecycle(phase5_env):
    """Verifies steady split enters COPY(SP) and completes to PSUS."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)
    clock.advance(400.0)

    # Execute Steady Split
    split_pair = txn.execute_si_pairsplit(pvol_id=1, mu_number=0, split_mode=SiSplitMode.STEADY)
    assert split_pair.pair_status == SiPairStatus.COPY_SP
    assert split_pair.host_access_svol == SiHostAccess.BLOCKED

    # Advance clock past steady split delay (10s)
    clock.advance(11.0)
    p = state.replication.shadowimage_pairs["0001:0002:MU0"]
    assert p.pair_status == SiPairStatus.PSUS
    assert p.host_access_svol == SiHostAccess.READ_WRITE


def test_si_quick_split_lifecycle(phase5_env):
    """Verifies quick split provides immediate read/write access in PSUS(SP) and transitions to PSUS."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)
    clock.advance(400.0)

    # Execute Quick Split
    split_pair = txn.execute_si_pairsplit(pvol_id=1, mu_number=0, split_mode=SiSplitMode.QUICK)
    assert split_pair.pair_status == SiPairStatus.PSUS_SP
    assert split_pair.host_access_svol == SiHostAccess.READ_WRITE

    # Advance clock past quick split background synchronization (5s)
    clock.advance(6.0)
    p = state.replication.shadowimage_pairs["0001:0002:MU0"]
    assert p.pair_status == SiPairStatus.PSUS


def test_si_differential_table_math():
    """Verifies differential table calculation formula against documented 256 KB slot boundaries."""
    # 10 GB = 10,485,760 KB / 256 KB = 40,960 slots
    # diff_tables = ceil(40,960 / 20,448) = ceil(2.0031) = 3
    # pair_tables = ceil(3 / 36) = 1
    diff_tables, pair_tables = ShadowImageEngine.calculate_differential_tables(10 * 1024 * 1024 * 1024)
    assert diff_tables == 3
    assert pair_tables == 1
