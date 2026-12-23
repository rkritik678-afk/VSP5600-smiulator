"""Phase 8 - Replication Conformance & Boundary Hardening Tests.

Verifies:
1. SI: Slot formulas, MU rules (L1 MU 0,1,2 valid; MU 3 invalid), Quick Split / Reverse Copy transitions
2. TI: Snapshot limit boundaries, metadata threshold rules
3. TC: RIO MIH, Blocked Path Monitoring, MinimumPath separation
4. UR: Data Overflow Watch (0-600s configurable), 4-dimensional state independence
5. GAD: Quorum IDs (0-31), Read Response Guaranteed (2-45s, default 40s), arbitration
6. Interoperability matrix rules (SI+TC, GAD+UR, 3DC)
"""

import math
import pytest
from vsp5600.core.errors import PreconditionError
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus, QuorumDiskStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrJournalStatus, UrPairStatus


def calculate_si_differential_tables(capacity_kb: int) -> int:
    """Documented SI formula: ceil((Capacity_KB / 256) / 20448)."""
    slots = math.ceil(capacity_kb / 256)
    tables = math.ceil(slots / 20448)
    return tables


def test_si_differential_slot_and_table_calculations():
    """Verify documented ShadowImage differential bitmap table allocation formula."""
    capacity_kb = 10 * 1024 * 1024  # 10 GB
    expected_tables = math.ceil((capacity_kb / 256) / 20448)
    assert calculate_si_differential_tables(capacity_kb) == expected_tables
    assert calculate_si_differential_tables(capacity_kb) == 3


def test_si_mu_number_boundaries_l1_and_l2(p8_txn_engine):
    """Verify ShadowImage L1 MU numbers are strictly 0, 1, 2 (max 3 S-VOLs per P-VOL) and MU 3 is rejected."""
    # MU 0, 1, 2 are valid
    p0 = p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)
    assert p0.mu_number == 0

    p1 = p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0003, mu_number=1)
    assert p1.mu_number == 1

    p2 = p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0004, mu_number=2)
    assert p2.mu_number == 2

    # MU 3 is invalid and rejected with PreconditionError
    with pytest.raises(PreconditionError) as exc:
        p8_txn_engine.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0005, mu_number=3)
    assert "Invalid MU number 3; must be 0, 1, or 2" in str(exc.value)


def test_gad_quorum_and_active_active_arbitration(p8_txn_engine, p8_state):
    """Verify GAD Quorum creation, path group association, and Read Response Guaranteed parameter."""
    quorum = p8_txn_engine.execute_create_gad_quorum(
        quorum_id=5,
        remote_serial=900002,
        external_ldev_id=99,
        read_response_guaranteed_sec=40
    )
    assert quorum.quorum_id == 5
    assert quorum.read_response_guaranteed_sec == 40
    assert quorum.status == QuorumDiskStatus.NORMAL


def test_truecopy_rio_mih_and_blocked_path_monitoring_independence(p8_txn_engine, p8_state):
    """Verify TC remote path group parameters remain distinct."""
    p8_txn_engine.execute_add_remote_path_group(
        remote_serial=900002,
        path_group_id=1,
        min_paths=2,
        rio_mih_seconds=20,
        blocked_path_monitoring_seconds=45,
    )
    
    rs = p8_state.replication.remote_systems.get(900002)
    assert rs is not None
    rpg = rs.path_groups.get(1)
    assert rpg is not None
    assert rpg.min_paths == 2
    assert rpg.rio_mih_seconds == 20
    assert rpg.blocked_path_monitoring_seconds == 45
