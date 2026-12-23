"""Comprehensive Backend & Integration Tests for:
- Senior Engineer Meeting Review (Anil Kumar 003.txt)
- Hitachi Device Manager (Storage Navigator) Administrator SOP PDF
- Hitachi Universal Volume Manager User Guide (rd703312.pdf)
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
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.services.auth_service import AuthService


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
    client = TestClient(app)
    return {"client": client, "state": state, "txn": txn, "auth": auth, "clock": clock}


def test_parity_group_and_pool_workflow(env):
    c = env["client"]
    drives_res = c.get("/api/v1/trainee/drives").json()
    avail = [d["drive_id"] for d in drives_res["drives"] if d["is_available"]]
    assert len(avail) >= 8

    # Wrong drive count rejected
    bad = c.post("/api/v1/trainee/parity-groups", json={
        "pg_id": "1-2", "raid_level": "RAID6", "layout": "6D+2P", "drive_ids": avail[:4]
    }).json()
    assert bad["success"] is False

    # Create PG 1-2 from 8 free drives
    pg_res = c.post("/api/v1/trainee/parity-groups", json={
        "pg_id": "1-2", "raid_level": "RAID6", "layout": "6D+2P", "drive_ids": avail[:8], "clpr_id": 1
    }).json()
    assert pg_res["success"] is True
    pg_usable = pg_res["parity_group"]["available_capacity_bytes"]
    assert pg_usable > 0

    # Duplicate drive reuse rejected
    dup = c.post("/api/v1/trainee/parity-groups", json={
        "pg_id": "1-3", "raid_level": "RAID6", "layout": "6D+2P", "drive_ids": avail[:8]
    }).json()
    assert dup["success"] is False

    # Create Pool backed by PG 1-2 — capacity must match PG usable automatically
    pool_res = c.post("/api/v1/trainee/pools", json={
        "pool_id": 1, "pool_name": "AUTO_POOL_1", "pool_type": "DP", "parity_group_ids": ["1-2"]
    }).json()
    assert pool_res["success"] is True
    assert pool_res["pool"]["total_capacity_bytes"] == pg_usable

    # Cannot reuse PG 1-2 in another pool
    dup_pool = c.post("/api/v1/trainee/pools", json={
        "pool_id": 2, "pool_name": "DUP_POOL", "pool_type": "DP", "parity_group_ids": ["1-2"]
    }).json()
    assert dup_pool["success"] is False

    # Cannot delete PG 1-2 while backing Pool 1
    del_pg_fail = c.delete("/api/v1/trainee/parity-groups/1-2").json()
    assert del_pg_fail["success"] is False

    # Edit Pool 1 thresholds
    upd_pool = c.put("/api/v1/trainee/pools/1", json={"warning_threshold_pct": 75, "depletion_threshold_pct": 95}).json()
    assert upd_pool["success"] is True

    # Delete Pool 1 releases PG 1-2, then PG 1-2 can be deleted
    assert c.delete("/api/v1/trainee/pools/1").json()["success"] is True
    assert c.delete("/api/v1/trainee/parity-groups/1-2").json()["success"] is True


def test_ports_host_groups_ldev_and_lun_lifecycle(env):
    c = env["client"]

    # Edit port settings
    edit_res = c.post("/api/v1/trainee/ports/edit", json={
        "port_ids": ["CL1-A"],
        "port_security_enabled": True,
        "speed": "16G",
        "fabric_mode": True,
        "connection_type": "P-to-P",
    }).json()
    assert edit_res["success"] is True
    ports = {p["port_id"]: p for p in c.get("/api/v1/trainee/ports").json()}
    assert ports["CL1-A"]["speed"] == "16G"
    assert ports["CL1-A"]["port_security_enabled"] is True

    # Host Mode catalog includes SOP presets & transparent note
    hm_cat = c.get("/api/v1/trainee/host-modes").json()
    assert len(hm_cat["sop_presets"]) >= 4
    assert "note" in hm_cat

    # Create Host Group across CL1-A and CL2-A with WWNs
    hg_res = c.post("/api/v1/trainee/host-groups/create", json={
        "name": "APP_CLUSTER",
        "port_ids": ["CL1-A", "CL2-A"],
        "host_mode": "09",
        "host_mode_options": [54, 68],
        "hosts": [{"wwn": "10:00:00:10:9B:11:22:33", "host_name": "APP_SRV01"}],
    }).json()
    assert hg_res["success"] is True
    assert len(hg_res["created"]) == 2
    hg_id = hg_res["created"][0]["host_group_id"]

    # Batch create 2 LDEVs in Pool 0
    ldev_res = c.post("/api/v1/trainee/ldevs/create", json={
        "provisioning_type": "DP",
        "pool_id": 0,
        "capacity_value": 20,
        "capacity_unit": "GB",
        "count": 2,
        "name_prefix": "DB_VOL_",
        "initial_number": "01",
    }).json()
    assert ldev_res["success"] is True
    assert len(ldev_res["created"]) == 2
    lid1 = ldev_res["created"][0]["ldev_id"]
    lid2 = ldev_res["created"][1]["ldev_id"]

    # Expand LDEV: reject <0.01GB additional
    bad_exp = c.post("/api/v1/trainee/ldevs/expand", json={
        "ldev_id": lid1, "mode": "additional", "capacity_value": 0.001, "capacity_unit": "GB"
    }).json()
    assert bad_exp["success"] is False

    # Expand LDEV by +10 GB
    ok_exp = c.post("/api/v1/trainee/ldevs/expand", json={
        "ldev_id": lid1, "mode": "additional", "capacity_value": 10, "capacity_unit": "GB"
    }).json()
    assert ok_exp["success"] is True
    assert ok_exp["new_size_bytes"] == 30 * 1024 ** 3

    # Map LUN batch
    map_res = c.post("/api/v1/trainee/hosts/map-lun-batch", json={
        "mappings": [{"port_id": "CL1-A", "host_group_id": hg_id, "ldev_id": lid1, "lun_id": 5}]
    }).json()
    assert map_res["success"] is True

    # Host visibility confirms device visible
    hsim = c.get("/api/v1/trainee/host-simulator").json()["hosts"]
    srv = next(h for h in hsim if h["host_id"] == "APP_SRV01")
    assert srv["visible_devices_count"] >= 1

    # Cannot change CL1-A to External while LU path exists (UVM Guide p. 4-2)
    ext_fail = c.post("/api/v1/trainee/ports/edit", json={
        "port_ids": ["CL1-A"], "port_attribute": "External"
    }).json()
    assert ext_fail["success"] is False

    # Cannot delete mapped LDEV or Host Group with LUN path
    assert c.post("/api/v1/trainee/ldevs/delete", json={"ldev_ids": [lid1]}).json()["success"] is False
    assert c.delete(f"/api/v1/trainee/host-groups/CL1-A/{hg_id}").json()["success"] is False

    # Unmap all paths for lid1, then delete lid1, lid2, and Host Group
    unmap_res = c.post("/api/v1/trainee/hosts/unmap-lun-batch", json={"delete_all_for_ldev_ids": [lid1]}).json()
    assert unmap_res["success"] is True
    assert c.post("/api/v1/trainee/ldevs/delete", json={"ldev_ids": [lid1, lid2]}).json()["success"] is True
    assert c.delete(f"/api/v1/trainee/host-groups/CL1-A/{hg_id}").json()["success"] is True


def test_uvm_full_external_storage_lifecycle(env):
    c = env["client"]

    # Discovery fails if port is not Attribute='External'
    bad_disc = c.post("/api/v1/trainee/uvm/discover-ports", json={"local_port_ids": ["CL1-B"]}).json()
    assert bad_disc["success"] is False

    # Configure CL1-B and CL2-B as External
    assert c.post("/api/v1/trainee/ports/edit", json={
        "port_ids": ["CL1-B", "CL2-B"], "port_attribute": "External"
    }).json()["success"] is True

    # Discover target ports
    disc = c.post("/api/v1/trainee/uvm/discover-ports", json={"local_port_ids": ["CL1-B", "CL2-B"]}).json()
    assert disc["success"] is True
    assert len(disc["discovered"]) > 0

    # Create External Path Group with 2 paths
    pg_res = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-VSP-01",
        "name": "EPathGroup0",
        "paths": [
            {"local_port_id": "CL1-B", "external_wwn": "50060E8005010205", "priority": 1},
            {"local_port_id": "CL2-B", "external_wwn": "50060E8005010206", "priority": 2},
        ],
    }).json()
    assert pg_res["success"] is True
    epg_id = pg_res["path_group"]["path_group_id"]

    # Reject mapping a Management LU
    ams_pg = c.post("/api/v1/trainee/uvm/path-groups", json={
        "external_system_id": "EXT-AMS-02",
        "name": "EPathGroupAMS",
        "paths": [{"local_port_id": "CL1-B", "external_wwn": "50060E801002010A", "priority": 1}],
    }).json()
    assert ams_pg["success"] is True
    mgmt_fail = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": ams_pg["path_group"]["path_group_id"], "ext_vol_id": "EXTVOL-05"
    }).json()
    assert mgmt_fail["success"] is False

    # Map EXTVOL-01 -> creates local external-backed LDEV
    map_res = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": epg_id,
        "ext_vol_id": "EXTVOL-01",
        "exg_id": "1-1",
        "cache_mode_enabled": True,
        "inflow_control_enabled": False,
        "clpr_id": 2,
        "mp_blade": "MPB1",
    }).json()
    assert map_res["success"] is True
    mv_id = map_res["mapped_volume"]["mapping_id"]
    local_ldev = map_res["mapped_volume"]["ldev_id"]
    assert local_ldev is not None

    # Remote command device forces Cache Mode = Disable
    cmd_res = c.post("/api/v1/trainee/uvm/volumes/map", json={
        "path_group_id": epg_id, "ext_vol_id": "EXTVOL-03", "cache_mode_enabled": True
    }).json()
    assert cmd_res["success"] is True
    assert cmd_res["mapped_volume"]["cache_mode_enabled"] is False
    cmd_mv_id = cmd_res["mapped_volume"]["mapping_id"]
    assert c.put(f"/api/v1/trainee/uvm/volumes/{cmd_mv_id}", json={"cache_mode_enabled": True}).json()["success"] is False

    # WWN tuning bounds check
    assert c.put("/api/v1/trainee/uvm/paths/wwn", json={
        "external_wwn": "50060E8005010205", "q_depth": 1  # below min 2
    }).json()["success"] is False
    assert c.put("/api/v1/trainee/uvm/paths/wwn", json={
        "external_wwn": "50060E8005010205", "q_depth": 16, "io_timeout_sec": 20, "path_blockade_watch_sec": 12
    }).json()["success"] is True

    # Removing active path before disconnect is blocked
    rem_fail = c.put(f"/api/v1/trainee/uvm/path-groups/{epg_id}/paths", json={
        "paths": [{"local_port_id": "CL2-B", "external_wwn": "50060E8005010206", "priority": 1}]
    }).json()
    assert rem_fail["success"] is False

    # Disconnect single path -> mapped volume becomes Warning (still 1 path normal)
    assert c.post("/api/v1/trainee/uvm/paths/disconnect", json={"mode": "port", "value": "CL1-B"}).json()["success"] is True
    ov = c.get("/api/v1/trainee/uvm/overview").json()
    mv_state = next(m for m in ov["mapped_volumes"] if m["mapping_id"] == mv_id)
    assert mv_state["status"] == "Warning"

    # Reconnect path -> recovers to Normal
    assert c.post("/api/v1/trainee/uvm/paths/reconnect", json={"mode": "port", "value": "CL1-B"}).json()["success"] is True
    ov2 = c.get("/api/v1/trainee/uvm/overview").json()
    mv_state2 = next(m for m in ov2["mapped_volumes"] if m["mapping_id"] == mv_id)
    assert mv_state2["status"] == "Normal"

    # Snapshot round-trip preserves UVM state & port attributes
    snap = SnapshotEngine.create_snapshot(env["state"], snapshot_id="SNAP-UVM")
    assert snap.get("checksum") or snap.get("sha256_checksum") or snap.get("metadata")
    SnapshotEngine.restore_snapshot(env["state"], snap)
    assert mv_id in env["state"].uvm.mapped_volumes
    assert env["state"].connectivity.ports["CL1-B"].port_attribute.value == "External"

    # Disconnect volume -> Delete mapping without force fails before disconnect, succeeds after
    assert c.delete(f"/api/v1/trainee/uvm/volumes/{mv_id}?force_without_destage=false").json()["success"] is False
    assert c.post(f"/api/v1/trainee/uvm/volumes/{mv_id}/disconnect", json={}).json()["success"] is True
    assert c.delete(f"/api/v1/trainee/uvm/volumes/{mv_id}").json()["success"] is True


def test_si_copy_pace_ti_pool_validation_and_user_edit(env):
    c = env["client"]

    # SI Copy Pace string label works
    si = c.post("/v1/objects/storages/900001/local-copypairs", json={
        "pvolLdevId": 0, "svolLdevId": 1, "muNumber": 0, "copyPace": "fast"
    })
    assert si.status_code == 202

    # TI Snapshot rejects nonexistent pool ID
    ti_bad = c.post("/v1/objects/storages/900001/snapshots", json={
        "pvolLdevId": 4, "svolLdevId": 5, "poolId": 99, "snapshotId": 1
    })
    assert ti_bad.status_code in (400, 404)

    # Create & Edit User role + lock
    assert c.post("/api/v1/trainee/users", json={"user_id": "qa_op", "role": "Storage Operator"}).json()["success"] is True
    upd = c.put("/api/v1/trainee/users/qa_op", json={"role": "Audit Log Viewer", "is_locked": True}).json()
    assert upd["success"] is True
    assert upd["user"]["status"] == "LOCKED"
    assert "View Only" in upd["user"]["role"]

    # Refuses locking built-in admin
    assert c.put("/api/v1/trainee/users/admin", json={"is_locked": True}).json()["success"] is False
