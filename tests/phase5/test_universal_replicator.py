"""Tests for Universal Replicator (UR) Asynchronous Remote Replication Engine.

Authoritative source: Hitachi Universal Replicator User Guide (MK-98RD9023-17).
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.replication.universal_replicator.engine import UniversalReplicatorEngine
from vsp5600.domain.replication.universal_replicator.models import UrJournalStatus, UrPairStatus


def test_ur_journal_lifecycle_and_pair_creation(phase5_env):
    """Verifies creating a Master Journal, assigning Journal Volumes, and creating a UR pair."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    # 1. Create Journal 10
    journal = txn.execute_create_ur_journal(journal_id=10, is_master=True)
    assert journal.journal_id == 10
    assert journal.status == UrJournalStatus.NORMAL

    # 2. Assign LDEV 0x0005 (10 GB) as Journal Volume
    txn.execute_add_journal_volume(journal_id=10, ldev_id=5)
    assert 5 in state.replication.ur_journals[10].journal_volume_ldevs

    # 3. Create UR pair (P-VOL 0x0001 -> Remote 560002 LDEV 0x0001)
    ur_pair = txn.execute_create_ur_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        journal_id=10,
        mirror_id=0
    )
    assert ur_pair.pair_status == UrPairStatus.COPY
    pair_key = "UR:0001:J10:M0:P"
    assert pair_key in state.replication.ur_pairs

    # Advance clock to complete initial async sync (10s)
    clock.advance(11.0)
    p = state.replication.ur_pairs[pair_key]
    assert p.pair_status == UrPairStatus.PAIR


def test_ur_journal_threshold_evaluation():
    """Verifies documented journal thresholds (80% inflow control, 100% halt)."""
    from vsp5600.domain.replication.universal_replicator.models import UrJournal

    j = UrJournal(journal_id=1, is_master=True, usage_percentage=50)
    assert UniversalReplicatorEngine.evaluate_journal_threshold(j) == UrJournalStatus.NORMAL

    # 80% Inflow Control
    j.usage_percentage = 85
    assert UniversalReplicatorEngine.evaluate_journal_threshold(j) == UrJournalStatus.HOLD

    # 100% Full / Halted
    j.usage_percentage = 100
    assert UniversalReplicatorEngine.evaluate_journal_threshold(j) == UrJournalStatus.HALTED


def test_ur_data_overflow_watch_configuration(phase5_env):
    """Verifies configurable Data Overflow Watch parameter."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    txn.execute_create_ur_journal(journal_id=20, is_master=True)
    txn.execute_set_journal_thresholds(
        journal_id=20,
        inflow_control_pct=85,
        overflow_watch_sec=300
    )

    j = state.replication.ur_journals[20]
    assert j.inflow_control_threshold == 85
    assert j.data_overflow_watch_seconds == 300
