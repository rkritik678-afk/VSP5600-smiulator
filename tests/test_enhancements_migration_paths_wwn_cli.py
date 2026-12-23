"""Comprehensive Tests for VSP 5600 Simulator Enhancements:
1. Volume Migration (External -> Internal)
2. Delete External Paths (single, multiple, active-path guard, last-path guard, consistency)
3. Host Group / WWN Login Status (dynamic connectivity derivation)
4. CLI & Brocade Fabric Log (empty history, port up/down, port flapping, invalid commands)
"""

import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.rest.app import create_app
from vsp5600.adapters.rest.trainee import create_trainee_router
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import LockManager
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultType
from vsp5600.domain.services.auth_service import AuthService


@pytest.fixture
def env():
    clock = SimulationClock()
    state = CanonicalStateTree.create_default()
    locks = LockManager()
    txn = TransactionEngine(state=state, lock_manager=locks, clock=clock)
    bus = SimulatorEventBus()
    auth = AuthService()
    faults = FaultEngine(txn, event_bus=bus)
    app = create_app(
        txn_engine=txn,
        auth_service=auth,
        fault_engine=faults,
        event_bus=bus,
        require_auth=False,
    )
    app.include_router(create_trainee_router(txn_engine=txn, event_bus=bus, auth_service=auth))
    client = TestClient(app)
    return {"client": client, "state": state, "txn": txn, "clock": clock, "faults": faults}


def _setup_external_volume(c: TestClient, ext_vol_id: str = "EXTVOL-01"):
    """Helper to configure External ports, path group with 2 paths, and map an external volume."""
    assert c.post("/api/v1/trainee/ports/edit", json={
        "port_ids": ["CL1-B", "CL2-B"], "port_attribute": "External"
    }).json()["success"] is True

    pg_res = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "name": "EPathGroup0",
        "paths": [
            {"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1},
            {"local_port_id": "CL2-B", "external_wwn": "50060E8005010206", "priority": 2},
        ],
    }).json()
    assert pg_res["success"] is True

    mv_res = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": pg_res["path_group"]["path_group_id"],
        "ext_vol_id": ext_vol_id,
        "exg_id": "1-1",
    }).json()
    assert mv_res["success"] is True
    return pg_res["path_group"], mv_res["mapped_volume"]


def _create_internal_ldev(c: TestClient, capacity_gb: int = 100, prefix: str = "MIG_DST_"):
    res = c.post("/api/v1/trainee/ldevs/create", json={
        "provisioning_type": "DP",
        "pool_id": 0,
        "capacity_value": capacity_gb,
        "capacity_unit": "GB",
        "count": 1,
        "name_prefix": prefix,
        "initial_number": "01",
    }).json()
    assert res["success"] is True
    return res["created"][0]["ldev_id"]


# ═══════════════════════════════════════════════════════════════════════════
# 1. VOLUME MIGRATION TESTS
# ═══════════════════════════════════════════════════════════════════════════

def test_volume_migration_happy_path_and_history_persistence(env):
    c = env["client"]
    _, mv = _setup_external_volume(c, "EXTVOL-01")  # 100 GB external volume
    src_ldev = mv["ldev_id"]
    dst_ldev = _create_internal_ldev(c, capacity_gb=100)

    ov_before = c.get("/api/v1/trainee/uvm/migrations").json()
    assert any(s["ldev_id"] == src_ldev and s["eligible"] for s in ov_before["source_volumes"])
    assert any(d["ldev_id"] == dst_ldev and d["eligible"] for d in ov_before["destination_volumes"])

    # Validate
    val = c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": dst_ldev
    }).json()
    assert val["success"] is True and val["valid"] is True

    # Start migration
    env["clock"].advance(10)
    started = c.post("/api/v1/trainee/uvm/migrations/start", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": dst_ldev
    }).json()
    assert started["success"] is True
    task_id = started["migration"]["task_id"]
    assert started["migration"]["status"] == "In Progress"

    # Duplicate migration attempt blocked while In Progress
    dup = c.post("/api/v1/trainee/uvm/migrations/start", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": dst_ldev
    }).json()
    assert dup["success"] is False

    # Complete migration
    env["clock"].advance(30)
    done = c.post(f"/api/v1/trainee/uvm/migrations/{task_id}/complete", json={}).json()
    assert done["success"] is True
    assert done["migration"]["status"] == "Completed"
    assert done["migration"]["progress_pct"] == 100
    assert done["migration"]["completion_time"] == env["clock"].current_time

    # History & eligibility consistency
    ov_after = c.get("/api/v1/trainee/uvm/migrations").json()
    assert ov_after["summary"]["completed_count"] == 1
    dst_entry = next(d for d in ov_after["destination_volumes"] if d["ldev_id"] == dst_ldev)
    assert dst_entry["eligible"] is False
    assert dst_entry["host_lu_path_count"] == 0

    # Snapshot round-trip preserves migration history
    snap = SnapshotEngine.create_snapshot(env["state"], snapshot_id="SNAP-MIG")
    env["state"].uvm.migrations.clear()
    SnapshotEngine.restore_snapshot(env["state"], snap)
    assert task_id in env["state"].uvm.migrations
    assert env["state"].uvm.migrations[task_id].status.value == "Completed"


def test_volume_migration_validations_and_failures(env):
    c = env["client"]
    _, mv = _setup_external_volume(c, "EXTVOL-01")
    src_ldev = mv["ldev_id"]
    small_dst = _create_internal_ldev(c, capacity_gb=20, prefix="SMALL_")
    full_dst = _create_internal_ldev(c, capacity_gb=100, prefix="GOOD_")
    mapped_dst = _create_internal_ldev(c, capacity_gb=100, prefix="MAPPED_")

    # Invalid source (internal LDEV 0)
    assert c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": 0, "dest_ldev_id": full_dst
    }).json()["success"] is False

    # Same source and destination
    assert c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": src_ldev
    }).json()["success"] is False

    # Invalid destination (external volume)
    assert c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": src_ldev
    }).json()["success"] is False
    assert c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": 99999
    }).json()["success"] is False

    # Insufficient capacity
    insuff = c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": small_dst
    }).json()
    assert insuff["success"] is False and "capacity" in insuff["error"].lower()

    # Mapped destination volume rejected
    assert c.post("/api/v1/trainee/hosts/map-lun-batch", json={
        "mappings": [{"port_id": "CL1-A", "host_group_id": 0, "ldev_id": mapped_dst, "lun_id": 10}]
    }).json()["success"] is True
    mapped_err = c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": mapped_dst
    }).json()
    assert mapped_err["success"] is False and "mapped" in mapped_err["error"].lower()

    # Disconnected external storage blocks migration
    assert c.post(f"/api/v1/trainee/uvm/volumes/{mv['mapping_id']}/disconnect", json={}).json()["success"] is True
    disc_err = c.post("/api/v1/trainee/uvm/migrations/validate", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": full_dst
    }).json()
    assert disc_err["success"] is False

    # Reconnect and test in-flight failure if destination is mapped before completion
    assert c.post(f"/api/v1/trainee/uvm/volumes/{mv['mapping_id']}/reconnect", json={}).json()["success"] is True
    started = c.post("/api/v1/trainee/uvm/migrations/start", json={
        "source_ldev_id": src_ldev, "dest_ldev_id": full_dst
    }).json()
    task_id = started["migration"]["task_id"]
    # Map destination mid-flight -> completion transitions cleanly to Failed
    assert c.post("/api/v1/trainee/hosts/map-lun-batch", json={
        "mappings": [{"port_id": "CL1-A", "host_group_id": 0, "ldev_id": full_dst, "lun_id": 11}]
    }).json()["success"] is True
    comp = c.post(f"/api/v1/trainee/uvm/migrations/{task_id}/complete", json={}).json()
    assert comp["success"] is False
    assert comp["migration"]["status"] == "Failed"


# ═══════════════════════════════════════════════════════════════════════════
# 2. DELETE EXTERNAL PATHS TESTS
# ═══════════════════════════════════════════════════════════════════════════

def test_delete_external_paths_lifecycle_and_guards(env):
    c = env["client"]
    pg, mv = _setup_external_volume(c, "EXTVOL-01")
    path_ids = [p["path_id"] for p in pg["paths"]]
    assert len(path_ids) == 2

    # Deleting an active (Normal) path is rejected
    active_fail = c.post("/api/v1/trainee/uvm/paths/delete", json={
        "path_ids": [path_ids[0]]
    }).json()
    assert active_fail["success"] is False

    # Disconnect first path -> single path deletion succeeds and updates connectivity
    assert c.post("/api/v1/trainee/uvm/paths/disconnect", json={
        "mode": "port", "value": "CL1-B"
    }).json()["success"] is True
    del_one = c.post("/api/v1/trainee/uvm/paths/delete", json={
        "path_ids": [path_ids[0]]
    }).json()
    assert del_one["success"] is True and del_one["deleted_count"] == 1

    ov = c.get("/api/v1/trainee/uvm/overview").json()
    assert len(ov["paths"]) == 1
    assert ov["paths"][0]["priority"] == 1

    # Disconnect remaining path -> deleting last path while volume is mapped is blocked
    assert c.post("/api/v1/trainee/uvm/paths/disconnect", json={
        "mode": "port", "value": "CL2-B"
    }).json()["success"] is True
    last_fail = c.post("/api/v1/trainee/uvm/paths/delete", json={
        "path_ids": [path_ids[1]]
    }).json()
    assert last_fail["success"] is False

    # Disconnect + delete mapped volume, then multiple/last path deletion succeeds
    assert c.post(f"/api/v1/trainee/uvm/volumes/{mv['mapping_id']}/disconnect", json={}).json()["success"] is True
    assert c.delete(f"/api/v1/trainee/uvm/volumes/{mv['mapping_id']}").json()["success"] is True
    del_last = c.post("/api/v1/trainee/uvm/paths/delete", json={
        "delete_all": True
    }).json()
    assert del_last["success"] is True and del_last["deleted_count"] == 1
    assert len(c.get("/api/v1/trainee/uvm/overview").json()["paths"]) == 0


# ═══════════════════════════════════════════════════════════════════════════
# 3. WWN LOGIN STATUS TESTS
# ═══════════════════════════════════════════════════════════════════════════

def test_wwn_login_status_dynamic_connectivity(env):
    c = env["client"]

    # Register WWN on CL1-A:0 with NO LUN mappings -> must be Logged Out
    wwn = "100000109B556677"
    assert c.post("/api/v1/trainee/hosts/register-initiator", json={
        "port_id": "CL1-A", "host_group_id": 0, "initiator_wwn": wwn
    }).json()["success"] is True

    hgs = c.get("/api/v1/trainee/hosts").json()
    hg = next(h for h in hgs if h["port_id"] == "CL1-A" and h["host_group_id"] == 0)
    st = next(s for s in hg["initiator_statuses"] if s["wwn"] == wwn)
    assert st["status"] == "Logged Out"
    assert st["connected_paths"] == 0

    # Add LUN path on CL1-A:0 -> dynamically transitions to Logged In
    assert c.post("/api/v1/trainee/hosts/map-lun-batch", json={
        "mappings": [{"port_id": "CL1-A", "host_group_id": 0, "ldev_id": 0, "lun_id": 0}]
    }).json()["success"] is True
    hg2 = next(h for h in c.get("/api/v1/trainee/hosts").json() if h["port_id"] == "CL1-A" and h["host_group_id"] == 0)
    st2 = next(s for s in hg2["initiator_statuses"] if s["wwn"] == wwn)
    assert st2["status"] == "Logged In"
    assert st2["connected_paths"] == 1

    # Disconnect port CL1-A -> dynamically transitions to Logged Out
    env["txn"].execute_set_port_state("CL1-A", PortState.BLOCKED)
    hg3 = next(h for h in c.get("/api/v1/trainee/hosts").json() if h["port_id"] == "CL1-A" and h["host_group_id"] == 0)
    st3 = next(s for s in hg3["initiator_statuses"] if s["wwn"] == wwn)
    assert st3["status"] == "Logged Out"

    # Reconnect port CL1-A -> back to Logged In
    env["txn"].execute_set_port_state("CL1-A", PortState.NORMAL)
    hg4 = next(h for h in c.get("/api/v1/trainee/hosts").json() if h["port_id"] == "CL1-A" and h["host_group_id"] == 0)
    st4 = next(s for s in hg4["initiator_statuses"] if s["wwn"] == wwn)
    assert st4["status"] == "Logged In"

    # Delete LUN path -> back to Logged Out
    assert c.post("/api/v1/trainee/hosts/unmap-lun", json={
        "port_id": "CL1-A", "host_group_id": 0, "lun_id": 0
    }).json()["success"] is True
    hg5 = next(h for h in c.get("/api/v1/trainee/hosts").json() if h["port_id"] == "CL1-A" and h["host_group_id"] == 0)
    st5 = next(s for s in hg5["initiator_statuses"] if s["wwn"] == wwn)
    assert st5["status"] == "Logged Out"


# ═══════════════════════════════════════════════════════════════════════════
# 4. BROCADE FABRICLOG & CLI TESTS
# ═══════════════════════════════════════════════════════════════════════════

def test_brocade_fabriclog_empty_events_flapping_and_errors(env):
    c = env["client"]

    # Empty event history handled cleanly without fabricating entries
    empty_res = c.post("/api/v1/trainee/cci/exec", json={"command": "fabriclog"}).json()
    assert empty_res["exit_code"] == 0
    assert "No fabric events recorded" in empty_res["stdout"]

    # Repeated port down/up/down transitions record PORT_DOWN, PORT_UP, and PORT_FLAPPING
    env["clock"].advance(5)
    env["txn"].execute_set_port_state("CL1-A", PortState.BLOCKED)
    env["clock"].advance(5)
    env["txn"].execute_set_port_state("CL1-A", PortState.NORMAL)
    env["clock"].advance(5)
    env["txn"].execute_set_port_state("CL1-A", PortState.BLOCKED)

    log_res = c.post("/api/v1/trainee/cci/exec", json={"command": "fabriclog --show"}).json()
    assert log_res["exit_code"] == 0
    out = log_res["stdout"]
    assert "PORT_DOWN" in out
    assert "PORT_UP" in out
    assert "PORT_FLAPPING" in out
    assert "CL1-A" in out

    # FaultEngine port failure also appears in fabriclog
    env["clock"].advance(10)
    env["faults"].inject_fault(FaultType.PORT_FAILURE, "CL2-A")
    log_flt = c.post("/api/v1/trainee/cci/exec", json={"command": "fabriclog CL2-A"}).json()
    assert log_flt["exit_code"] == 0
    assert "CL2-A" in log_flt["stdout"]

    # Invalid option / unknown command rejected properly
    bad_opt = c.post("/api/v1/trainee/cci/exec", json={"command": "fabriclog --invalid"}).json()
    assert bad_opt["exit_code"] != 0
    bad_cmd = c.post("/api/v1/trainee/cci/exec", json={"command": "not_a_real_command"}).json()
    assert bad_cmd["exit_code"] != 0
