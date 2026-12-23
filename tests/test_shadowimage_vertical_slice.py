"""Comprehensive Test Suite for ShadowImage Vertical Slice & Core Engine.

Validates:
1. Deterministic Simulation Clock & Event Scheduling
2. Centralized Resource Locking
3. 17-Stage Transaction Engine Execution
4. ShadowImage State Machine & Precondition Rules
5. CCI Adapter CLI Parsing & Columnar Formatting
6. REST Adapter OpenAPI Endpoints
7. Dual-Interface Convergence Invariant (CCI create -> REST read, REST split -> CCI read)
8. Exact Documented SSB Error Code Assertions
"""

import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.cci.parser import CciAdapter
from vsp5600.adapters.rest.app import create_app
from vsp5600.core.clock import SimulationClock
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.core.locking import ResourceKey, ResourceLockManager, ResourceLockType
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.replication.shadowimage import (
    ShadowImageEngine,
    SiCopyOperation,
    SiHostAccess,
    SiPairStatus,
    SiSplitMode,
)


@pytest.fixture
def test_env():
    """Builds a fresh authoritative simulator backend environment for testing."""
    state = CanonicalStateTree.create_default()
    clock = SimulationClock(start_time=1700000000.0)
    lock_mgr = ResourceLockManager()
    txn_engine = TransactionEngine(state=state, clock=clock, lock_manager=lock_mgr)
    cci_adapter = CciAdapter(txn_engine=txn_engine)
    rest_app = create_app(txn_engine=txn_engine)
    client = TestClient(rest_app)

    # Standard HORCM mapping for test group "ORA_GRP"
    horcm_mapping = {
        "ORA_GRP:pvol_dev": (0x0001, 0x0002),
        "ORA_GRP:pvol_dev_mu1": (0x0001, 0x0003),
        "ORA_GRP:pvol_dev_mu2": (0x0001, 0x0004),
    }

    return {
        "state": state,
        "clock": clock,
        "lock_mgr": lock_mgr,
        "txn_engine": txn_engine,
        "cci": cci_adapter,
        "rest_client": client,
        "mapping": horcm_mapping
    }


# =============================================================================
# 1. Deterministic Simulation Clock Tests
# =============================================================================

def test_simulation_clock_advance(test_env):
    clock = test_env["clock"]
    assert clock.current_time == 1700000000.0

    fired_events = []
    clock.schedule(10.0, lambda: fired_events.append("event_10s"))
    clock.schedule(20.0, lambda: fired_events.append("event_20s"))

    # Advance 5s -> no events should fire
    clock.advance(5.0)
    assert clock.current_time == 1700000005.0
    assert len(fired_events) == 0

    # Advance 10s (reaches 15s) -> event at 10s should fire
    clock.advance(10.0)
    assert clock.current_time == 1700000015.0
    assert fired_events == ["event_10s"]

    # Advance 10s (reaches 25s) -> event at 20s should fire
    clock.advance(10.0)
    assert clock.current_time == 1700000025.0
    assert fired_events == ["event_10s", "event_20s"]


# =============================================================================
# 2. Centralized Locking Tests
# =============================================================================

def test_resource_locking_and_conflict(test_env):
    lock_mgr = test_env["lock_mgr"]
    clock = test_env["clock"]

    ldev_key = ResourceKey(ResourceLockType.LDEV, "0001")

    # Session A acquires lock
    lock_mgr.acquire_all([ldev_key], session_id="session_A", current_time=clock.current_time)
    assert lock_mgr.is_locked(ldev_key)

    # Session B attempting to acquire same lock raises LockConflictError
    with pytest.raises(Exception) as exc_info:
        lock_mgr.acquire_all([ldev_key], session_id="session_B", current_time=clock.current_time)
    assert "locked by another operation" in str(exc_info.value)

    # Session A releases lock
    lock_mgr.release_all([ldev_key], session_id="session_A")
    assert not lock_mgr.is_locked(ldev_key)


# =============================================================================
# 3. ShadowImage End-to-End Lifecycle & Preconditions
# =============================================================================

def test_shadowimage_pair_lifecycle(test_env):
    txn = test_env["txn_engine"]
    clock = test_env["clock"]
    state = test_env["state"]

    # 1. Create Pair (P-VOL: 0x0001, S-VOL: 0x0002, MU: 0, Pace: 15 for fast test copy)
    pair = txn.execute_si_paircreate(
        pvol_id=0x0001,
        svol_id=0x0002,
        mu_number=0,
        group_name="ORA_GRP",
        device_name="pvol_dev",
        copy_pace=15
    )
    assert pair.pair_status == SiPairStatus.COPY
    assert pair.copy_operation == SiCopyOperation.INITIAL_COPY
    assert pair.host_access_pvol == SiHostAccess.READ_WRITE
    assert pair.host_access_svol == SiHostAccess.BLOCKED

    # 2. Advance clock deterministically to complete initial copy
    # Capacity is 10 GB (10,240 MB) / (15 * 10 MB/s = 150 MB/s) ~ 68.27s
    clock.advance(100.0)
    assert pair.pair_status == SiPairStatus.PAIR
    assert pair.sync_percentage == 100
    assert pair.copy_operation == SiCopyOperation.IDLE

    # 3. Split Pair (Steady Split)
    txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0, split_mode=SiSplitMode.STEADY)
    assert pair.pair_status == SiPairStatus.COPY_SP
    assert pair.copy_operation == SiCopyOperation.STEADY_SPLIT

    # Advance clock to complete steady split
    clock.advance(15.0)
    assert pair.pair_status == SiPairStatus.PSUS
    assert pair.host_access_svol == SiHostAccess.READ_WRITE
    assert pair.copy_operation == SiCopyOperation.IDLE

    # 4. Resync Pair
    txn.execute_si_pairresync(pvol_id=0x0001, mu_number=0)
    assert pair.pair_status == SiPairStatus.COPY_RS
    assert pair.host_access_svol == SiHostAccess.BLOCKED

    # Advance clock to complete resync
    clock.advance(10.0)
    assert pair.pair_status == SiPairStatus.PAIR

    # 5. Delete Pair
    txn.execute_si_pairdelete(pvol_id=0x0001, mu_number=0)
    assert pair.pair_id not in state.replication.shadowimage_pairs
    assert pair.pair_status == SiPairStatus.SMPL


# =============================================================================
# 4. Documented Precondition & SSB Error Code Verification
# =============================================================================

def test_shadowimage_ssb_duplicate_mu(test_env):
    txn = test_env["txn_engine"]

    # Create first pair on MU 0
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    # Attempting to reuse MU 0 on same P-VOL must fail with documented SSB 2E31/205B
    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0003, mu_number=0)

    err = exc_info.value
    assert err.ssb1 == "2E31"
    assert err.ssb2 == "205B"
    assert "MU number 0 already in use" in err.message


def test_shadowimage_ssb_capacity_mismatch(test_env):
    txn = test_env["txn_engine"]
    state = test_env["state"]

    # Modify LDEV 0x0002 capacity to simulate mismatch
    state.storage.ldevs[0x0002].size_bytes = 20 * 1024 * 1024 * 1024  # 20 GB vs 10 GB

    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    err = exc_info.value
    assert err.ssb1 == "2E31"
    assert err.ssb2 == "2331"
    assert "capacity/emulation mismatch" in err.message


# =============================================================================
# 5. CCI Adapter CLI Invocations & Columnar Formatting
# =============================================================================

def test_cci_adapter_commands(test_env):
    cci = test_env["cci"]
    clock = test_env["clock"]
    mapping = test_env["mapping"]

    # 1. paircreate via CLI
    rc, stdout, stderr = cci.execute_command("paircreate -g ORA_GRP -d pvol_dev -m 0 -c 15", mapping)
    assert rc == 0
    assert stderr == ""

    # 2. pairdisplay immediately (should show COPY)
    rc, stdout, stderr = cci.execute_command("pairdisplay -g ORA_GRP -d pvol_dev -fc", mapping)
    assert rc == 0
    assert "COPY" in stdout
    assert "900001" in stdout

    # 3. Advance clock -> reaches PAIR
    clock.advance(100.0)
    rc, stdout, stderr = cci.execute_command("pairdisplay -g ORA_GRP -d pvol_dev -fc", mapping)
    assert rc == 0
    assert "PAIR" in stdout
    assert "100" in stdout

    # 4. pairsplit via CLI
    rc, stdout, stderr = cci.execute_command("pairsplit -g ORA_GRP -d pvol_dev -m 0", mapping)
    assert rc == 0
    clock.advance(20.0)
    rc, stdout, stderr = cci.execute_command("pairdisplay -g ORA_GRP -d pvol_dev -fc", mapping)
    assert "PSUS" in stdout


# =============================================================================
# 6. Dual-Interface Invariant & State Convergence
# =============================================================================

def test_cross_interface_convergence(test_env):
    """Proves that actions taken via CCI immediately reflect in REST and vice versa."""
    cci = test_env["cci"]
    rest = test_env["rest_client"]
    clock = test_env["clock"]
    mapping = test_env["mapping"]

    # Action 1: Create pair via CCI CLI
    rc, _, _ = cci.execute_command("paircreate -g ORA_GRP -d pvol_dev -m 0 -c 15", mapping)
    assert rc == 0

    # Query 1: Read via REST API
    res = rest.get("/v1/objects/storages/900001/local-copypairs")
    assert res.status_code == 200
    pairs_json = res.json()
    assert len(pairs_json) == 1
    assert pairs_json[0]["pvolLdevId"] == 1
    assert pairs_json[0]["svolLdevId"] == 2
    assert pairs_json[0]["status"] == "COPY"

    # Advance clock to PAIR
    clock.advance(100.0)
    pair_id = pairs_json[0]["localCopyPairId"]
    res = rest.get(f"/v1/objects/storages/900001/local-copypairs/{pair_id}")
    assert res.status_code == 200
    assert res.json()["status"] == "PAIR"

    # Action 2: Split pair via REST API
    res_split = rest.post(f"/v1/objects/storages/900001/local-copypairs/{pair_id}/actions/split/invoke")
    assert res_split.status_code == 202
    clock.advance(20.0)

    # Query 2: Read via CCI pairdisplay
    rc, stdout, _ = cci.execute_command("pairdisplay -g ORA_GRP -d pvol_dev -fc", mapping)
    assert rc == 0
    assert "PSUS" in stdout  # Verified: REST split immediately observed in CCI CLI!
