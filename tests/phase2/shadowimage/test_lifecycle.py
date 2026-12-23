"""ShadowImage Pair Lifecycle and State Progression Tests.

Validates:
- Full state transition sequence (SMPL -> COPY -> PAIR -> PSUS -> PAIR -> SMPL)
- Immediate split paircreate (-split flag)
- Steady Split vs Quick Split host access and background progression
- Forward Delta Resync
- Deletion lifecycle
- Explicit Preconditions Rule (clock advance alone does not trigger uninitiated transitions)
"""

import pytest
from vsp5600.domain.replication.shadowimage import (
    SiCopyOperation,
    SiHostAccess,
    SiPairStatus,
    SiSplitMode,
)


def test_standard_initial_copy_progression(phase2_env):
    """Verifies standard initial copy progression from COPY to PAIR upon clock advance."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]

    pair = txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    assert pair.pair_status == SiPairStatus.COPY
    assert pair.copy_operation == SiCopyOperation.INITIAL_COPY

    # Clock advance to completion
    clock.advance(100.0)
    assert pair.pair_status == SiPairStatus.PAIR
    assert pair.copy_operation == SiCopyOperation.IDLE
    assert pair.sync_percentage == 100


def test_immediate_split_paircreate(phase2_env):
    """Verifies paircreate with split_immediately=True transitions directly to PSUS after copy."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]

    pair = txn.execute_si_paircreate(
        pvol_id=0x0001,
        svol_id=0x0002,
        mu_number=0,
        copy_pace=15,
        split_immediately=True
    )
    assert pair.pair_status == SiPairStatus.COPY

    clock.advance(100.0)
    assert pair.pair_status == SiPairStatus.PSUS
    assert pair.host_access_svol == SiHostAccess.READ_WRITE
    assert pair.last_split_at is not None
    assert pair.last_split_at <= clock.current_time



def test_steady_split_lifecycle(phase2_env):
    """Verifies Steady Split: PAIR -> COPY(SP) -> PSUS."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]

    pair = txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    clock.advance(100.0)
    assert pair.pair_status == SiPairStatus.PAIR

    # Invoke Steady Split
    txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0, split_mode=SiSplitMode.STEADY)
    assert pair.pair_status == SiPairStatus.COPY_SP
    assert pair.copy_operation == SiCopyOperation.STEADY_SPLIT

    # Clock advance to split completion
    clock.advance(15.0)
    assert pair.pair_status == SiPairStatus.PSUS
    assert pair.copy_operation == SiCopyOperation.IDLE
    assert pair.host_access_svol == SiHostAccess.READ_WRITE


def test_quick_split_lifecycle(phase2_env):
    """Verifies Quick Split: PAIR -> PSUS(SP) with instantaneous S-VOL Read/Write -> PSUS."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]

    pair = txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    clock.advance(100.0)
    assert pair.pair_status == SiPairStatus.PAIR

    # Invoke Quick Split
    txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0, split_mode=SiSplitMode.QUICK)
    assert pair.pair_status == SiPairStatus.PSUS_SP
    assert pair.copy_operation == SiCopyOperation.QUICK_SPLIT
    # S-VOL is immediately accessible for read/write in Quick Split mode
    assert pair.host_access_svol == SiHostAccess.READ_WRITE

    # Complete background delta copy
    clock.advance(10.0)
    assert pair.pair_status == SiPairStatus.PSUS
    assert pair.copy_operation == SiCopyOperation.IDLE


def test_resync_and_delete_lifecycle(phase2_env):
    """Verifies Resync from PSUS -> COPY(RS) -> PAIR, followed by deletion."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]
    state = phase2_env["state"]

    pair = txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    clock.advance(100.0)
    txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0, split_mode=SiSplitMode.STEADY)
    clock.advance(15.0)
    assert pair.pair_status == SiPairStatus.PSUS

    # Resync
    txn.execute_si_pairresync(pvol_id=0x0001, mu_number=0)
    assert pair.pair_status == SiPairStatus.COPY_RS
    assert pair.host_access_svol == SiHostAccess.BLOCKED

    clock.advance(10.0)
    assert pair.pair_status == SiPairStatus.PAIR

    # Delete pair
    txn.execute_si_pairdelete(pvol_id=0x0001, mu_number=0)
    assert pair.pair_id not in state.replication.shadowimage_pairs
    assert pair.pair_status == SiPairStatus.SMPL


def test_clock_advance_does_not_mutate_idle_state(phase2_env):
    """Verifies Explicit Preconditions Rule: advancing clock on a PAIR or PSUS pair does not alter state."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]

    pair = txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    clock.advance(100.0)
    assert pair.pair_status == SiPairStatus.PAIR

    # Advance clock by 10,000 seconds -> pair must stay strictly PAIR
    clock.advance(10000.0)
    assert pair.pair_status == SiPairStatus.PAIR
    assert pair.copy_operation == SiCopyOperation.IDLE
