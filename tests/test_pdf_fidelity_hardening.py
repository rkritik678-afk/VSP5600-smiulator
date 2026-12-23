"""PDF Fidelity Hardening Tests derived directly from:
- Hitachi Device Manager (Storage Navigator) Administrator 2.pdf
- Hitachi Virtual Storage Platform Hitachi Universal Volume Manager User Guide (rd703312.pdf)
"""

import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.rest.app import create_app
from vsp5600.adapters.rest.trainee import create_trainee_router
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import LockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.uvm.engine import CONTROL_INFO_BLOCKS


@pytest.fixture
def env():
    clock = SimulationClock()
    state = CanonicalStateTree.create_default()
    locks = LockManager()
    txn = TransactionEngine(state=state, lock_manager=locks, clock=clock)
    bus = SimulatorEventBus()
    auth = AuthService()
    app = create_app(txn_engine=txn, auth_service=auth, event_bus=bus, require_auth=False)
    app.include_router(create_trainee_router(txn_engine=txn, event_bus=bus, auth_service=auth))
    return {"client": TestClient(app), "state": state}


def _setup_external_ports(c: TestClient, port_ids=("CL1-B", "CL2-B")):
    res = c.post("/api/v1/trainee/ports/edit", json={
        "port_ids": list(port_ids), "port_attribute": "External"
    }).json()
    assert res["success"] is True


def test_duplicate_host_group_name_on_same_port_rejected(env):
    c = env["client"]
    first = c.post("/api/v1/trainee/host-groups/create", json={
        "name": "SQL_CLUST_A", "port_ids": ["CL1-A"], "host_mode": "09"
    }).json()
    assert first["success"] is True

    dup = c.post("/api/v1/trainee/host-groups/create", json={
        "name": "sql_clust_a", "port_ids": ["CL1-A"], "host_mode": "09"
    }).json()
    assert dup["success"] is False

    # Same name on a different port IS allowed (SOP PDF §2 cluster pattern)
    other_port = c.post("/api/v1/trainee/host-groups/create", json={
        "name": "SQL_CLUST_A", "port_ids": ["CL2-A"], "host_mode": "09"
    }).json()
    assert other_port["success"] is True


def test_uvm_control_info_blocks_deduction(env):
    """rd703312.pdf pp. 2-9..2-10: non-OPEN-V emulations deduct control information area blocks."""
    c = env["client"]
    _setup_external_ports(c, ("CL1-B",))
    pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "paths": [{"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1}],
    }).json()
    assert pg["success"] is True
    pg_id = pg["path_group"]["path_group_id"]

    src_bytes = env["state"].uvm.discovered_volumes["EXTVOL-01"].capacity_bytes
    mv = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": pg_id,
        "ext_vol_id": "EXTVOL-01",
        "exg_id": "2-5",
        "allow_simultaneous_ldev_creation": True,
        "use_external_system_config": False,
        "base_emulation_type": "OPEN-3",
    }).json()
    assert mv["success"] is True
    expected = src_bytes - (CONTROL_INFO_BLOCKS["OPEN-3"] * 512)
    assert mv["mapped_volume"]["capacity_bytes"] == expected
    assert mv["mapped_volume"]["exg_id"] == "2-5"

    # Properties endpoint exposes control_info_blocks & path details
    props = c.get(f"/api/v1/trainee/uvm/volumes/{mv['mapped_volume']['mapping_id']}/properties").json()
    assert props["success"] is True
    assert props["control_info_blocks"] == 11_520
    assert props["host_io_ready"] is False
    assert len(props["external_paths"]) == 1


def test_uvm_remote_command_device_table_b1_rules(env):
    """rd703312.pdf p. 4-8..4-9 & Table B-1 p. B-3."""
    c = env["client"]
    _setup_external_ports(c, ("CL1-B",))
    pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "paths": [{"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1}],
    }).json()
    pg_id = pg["path_group"]["path_group_id"]

    # Reject if use_external_system_config is False
    bad1 = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": pg_id,
        "ext_vol_id": "EXTVOL-03",
        "allow_simultaneous_ldev_creation": True,
        "use_external_system_config": False,
        "base_emulation_type": "OPEN-3",
    }).json()
    assert bad1["success"] is False

    # Reject if allow_simultaneous_ldev_creation is False
    bad2 = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": pg_id,
        "ext_vol_id": "EXTVOL-03",
        "allow_simultaneous_ldev_creation": False,
        "use_external_system_config": True,
    }).json()
    assert bad2["success"] is False

    # Succeeds with both Yes; forces OPEN-V & Cache Mode Disable
    ok = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": pg_id,
        "ext_vol_id": "EXTVOL-03",
        "allow_simultaneous_ldev_creation": True,
        "use_external_system_config": True,
        "cache_mode_enabled": True,
    }).json()
    assert ok["success"] is True
    assert ok["mapped_volume"]["emulation_type"] == "OPEN-V"
    assert ok["mapped_volume"]["cache_mode_enabled"] is False


def test_uvm_path_limit_and_exg_bounds(env):
    """rd703312.pdf p. 2-3 (max 8 paths), p. 4-8 (ExG 1-1..16384-4096)."""
    c = env["client"]
    _setup_external_ports(c, ("CL1-B",))
    # Invalid ExG formats/bounds
    pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "paths": [{"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1}],
    }).json()
    pg_id = pg["path_group"]["path_group_id"]

    for bad_exg in ("0-1", "1-0", "16385-1", "1-4097", "badformat"):
        res = c.post("/api/v1/trainee/uvm/volumes/map", json={
            "path_group_id": pg_id, "ext_vol_id": "EXTVOL-01", "exg_id": bad_exg
        }).json()
        assert res["success"] is False, f"Expected failure for ExG '{bad_exg}'"

    # More than 8 paths rejected
    nine_paths = [{"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": i} for i in range(1, 10)]
    res9 = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01", "paths": nine_paths
    }).json()
    assert res9["success"] is False


def test_uvm_single_path_mode_locks_lb_disable(env):
    """rd703312.pdf p. 5-6: Single path mode cannot change Load Balance Mode from Disable."""
    c = env["client"]
    _setup_external_ports(c, ("CL1-B",))
    ams_pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-AMS-02",
        "paths": [{"local_port_id": "CL1-B", "external_wwn": "50060E801002010A", "priority": 1}],
    }).json()
    mv = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": ams_pg["path_group"]["path_group_id"],
        "ext_vol_id": "EXTVOL-04",
        "load_balance_mode": "Normal Round-robin",
    }).json()
    assert mv["success"] is True
    assert mv["mapped_volume"]["load_balance_mode"] == "Disable"

    upd = c.put(f"/api/v1/trainee/uvm/volumes/{mv['mapped_volume']['mapping_id']}", json={
        "load_balance_mode": "Extended Round-robin"
    }).json()
    assert upd["success"] is False


def test_uvm_pool_vol_cache_mode_locked(env):
    """rd703312.pdf p. 3-3, 5-11: Pool-VOL external volume Cache Mode cannot be toggled."""
    c = env["client"]
    _setup_external_ports(c, ("CL1-B",))
    pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "paths": [{"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1}],
    }).json()
    mv = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": pg["path_group"]["path_group_id"],
        "ext_vol_id": "EXTVOL-01",
        "cache_mode_enabled": False,
    }).json()
    assert mv["success"] is True
    lid = mv["mapped_volume"]["ldev_id"]
    env["state"].storage.ldevs[lid].is_pool_vol = True

    chg = c.put(f"/api/v1/trainee/uvm/volumes/{mv['mapped_volume']['mapping_id']}", json={
        "cache_mode_enabled": True
    }).json()
    assert chg["success"] is False


def test_uvm_atomic_system_disconnect_no_partial_state(env):
    """rd703312.pdf p. 5-14..5-15: System disconnect must fail atomically without disconnecting unaffected volumes."""
    c = env["client"]
    _setup_external_ports(c, ("CL1-B",))
    pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "paths": [{"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1}],
    }).json()
    pg_id = pg["path_group"]["path_group_id"]

    mv1 = c.post("/api/v1/trainee/uvm/volumes/map", json={"path_group_id": pg_id, "ext_vol_id": "EXTVOL-01"}).json()
    mv2 = c.post("/api/v1/trainee/uvm/volumes/map", json={"path_group_id": pg_id, "ext_vol_id": "EXTVOL-02"}).json()
    assert mv1["success"] and mv2["success"]

    # Mark second mapped volume as a Pool-VOL blocker
    env["state"].storage.ldevs[mv2["mapped_volume"]["ldev_id"]].is_pool_vol = True

    fail = c.post("/api/v1/trainee/uvm/systems/EXT-VSP-01/disconnect", json={}).json()
    assert fail["success"] is False

    # Verify FIRST volume stayed Normal (no partial disconnect!)
    ov = c.get("/api/v1/trainee/uvm/overview").json()
    m1_state = next(m for m in ov["mapped_volumes"] if m["mapping_id"] == mv1["mapped_volume"]["mapping_id"])
    assert m1_state["status"] == "Normal"


def test_uvm_disconnect_reconnect_by_wwn(env):
    """rd703312.pdf pp. 5-9..5-10, D-35..D-37: Disconnect/Reconnect External Paths By External WWNs."""
    c = env["client"]
    _setup_external_ports(c, ("CL1-B", "CL2-B"))
    pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "paths": [
            {"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1},
            {"local_port_id": "CL2-B", "external_wwn": "50060E8005010206", "priority": 2},
        ],
    }).json()
    assert pg["success"] is True

    dres = c.post("/api/v1/trainee/uvm/paths/disconnect", json={"mode": "wwn", "value": "50:06:0E:80:05:01:02:05"}).json()
    assert dres["success"] is True
    assert dres["affected_paths"] == 1

    rres = c.post("/api/v1/trainee/uvm/paths/reconnect", json={"mode": "wwn", "value": "50060E8005010205"}).json()
    assert rres["success"] is True
    assert rres["affected_paths"] == 1
