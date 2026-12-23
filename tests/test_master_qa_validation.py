"""Master QA Validation & Regression Tests for Hitachi VSP 5600 Simulator.

Covers end-to-end validation rules, referential integrity guards, cross-subsystem
fault/FRU/port propagation, live WebSocket event broadcasting, auth enforcement,
and snapshot/restore fidelity on an isolated app instance.
"""

import concurrent.futures
import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.rest.app import create_app
from vsp5600.adapters.rest.trainee import create_trainee_router
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import LockManager
from vsp5600.core.replay import ReplayEngine
from vsp5600.core.state import CanonicalStateTree, seed_demo_topology
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.registry import FaultRegistry
from vsp5600.domain.monitoring.engine import MonitoringEngine
from vsp5600.domain.scenarios.engine import ScenarioEngine
from vsp5600.domain.scenarios.registry import ScenarioRegistry
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.services.job_service import JobService
from vsp5600.domain.training.engine import TrainingEngine


@pytest.fixture
def qa_env():
    clock = SimulationClock()
    state = CanonicalStateTree.create_default()
    seed_demo_topology(state)
    txn = TransactionEngine(state=state, lock_manager=LockManager(), clock=clock)
    bus = SimulatorEventBus()
    faults = FaultEngine(txn, registry=FaultRegistry(), event_bus=bus)
    monitoring = MonitoringEngine(state, fault_engine=faults)
    replay = ReplayEngine(clock)
    scenarios = ScenarioEngine(registry=ScenarioRegistry(), event_bus=bus)
    training = TrainingEngine(scenarios, faults, clock)
    app = create_app(
        txn_engine=txn,
        auth_service=AuthService(),
        job_service=JobService(),
        fault_engine=faults,
        monitoring_engine=monitoring,
        replay_engine=replay,
        scenario_engine=scenarios,
        training_engine=training,
        event_bus=bus,
    )
    app.include_router(create_trainee_router(txn_engine=txn, event_bus=bus, monitoring_engine=monitoring))
    return TestClient(app), state


# ─── DEF-01..DEF-07: CCI Validation & Referential Integrity ─────────────────

def test_cci_ldev_validation_guards(qa_env):
    c, _ = qa_env
    # Zero capacity
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add ldev -ldev_id 0x0090 -pool_id 0 -capacity 0G"}).json()["exit_code"] != 0
    # Negative capacity
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add ldev -ldev_id 0x0091 -pool_id 0 -capacity -10G"}).json()["exit_code"] != 0
    # Nonexistent pool
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add ldev -ldev_id 0x0092 -pool_id 99 -capacity 10G"}).json()["exit_code"] != 0
    # Duplicate LDEV ID
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add ldev -ldev_id 0x0000 -pool_id 0 -capacity 10G"}).json()["exit_code"] != 0
    # Delete mapped & paired LDEV 0
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom delete ldev -ldev_id 0x0000"}).json()["exit_code"] != 0
    # Delete replicated LDEV 8 (TC)
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom delete ldev -ldev_id 0x0008"}).json()["exit_code"] != 0
    # Delete journal volume LDEV 14
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom delete ldev -ldev_id 0x000E"}).json()["exit_code"] != 0


def test_cci_pool_validation_and_capacity_tracking(qa_env):
    c, _ = qa_env
    base_used = c.get("/api/v1/trainee/storage").json()["pools"][0]["used_capacity_bytes"]
    assert base_used == 16 * 10 * 1024**3

    # Zero pool capacity rejected
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add dp_pool -pool_id 42 -capacity 0G"}).json()["exit_code"] != 0
    # Duplicate pool rejected
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add dp_pool -pool_id 0 -capacity 100G"}).json()["exit_code"] != 0
    # Delete pool 0 with bound LDEVs rejected
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom delete dp_pool -pool_id 0"}).json()["exit_code"] != 0

    # Valid add -> extend (TB) -> delete updates pool capacity accurately
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add ldev -ldev_id 0x0050 -pool_id 0 -capacity 500G"}).json()["exit_code"] == 0
    assert c.get("/api/v1/trainee/storage").json()["pools"][0]["used_capacity_bytes"] == base_used + 500 * 1024**3
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom extend ldev -ldev_id 0x0050 -capacity 1T"}).json()["exit_code"] == 0
    assert c.get("/api/v1/trainee/storage").json()["pools"][0]["used_capacity_bytes"] == base_used + 500 * 1024**3 + 1024**4
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom delete ldev -ldev_id 0x0050"}).json()["exit_code"] == 0
    assert c.get("/api/v1/trainee/storage").json()["pools"][0]["used_capacity_bytes"] == base_used


# ─── DEF-08..DEF-11: SAN Connectivity Validation ────────────────────────────

def test_san_initiator_and_lun_mapping_guards(qa_env):
    c, _ = qa_env
    # Unknown port
    assert not c.post("/api/v1/trainee/hosts/register-initiator", json={"port_id": "NO-SUCH-PORT", "host_group_id": 0, "initiator_wwn": "100000109B000077"}).json()["success"]
    # Empty WWPN
    assert not c.post("/api/v1/trainee/hosts/register-initiator", json={"port_id": "CL1-A", "host_group_id": 0, "initiator_wwn": "   "}).json()["success"]
    # Duplicate WWPN
    assert not c.post("/api/v1/trainee/hosts/register-initiator", json={"port_id": "CL1-A", "host_group_id": 0, "initiator_wwn": "100000109B000001"}).json()["success"]
    # Negative LUN ID
    assert not c.post("/api/v1/trainee/hosts/map-lun", json={"port_id": "CL1-A", "host_group_id": 0, "lun_id": -1, "ldev_id": 1}).json()["success"]
    # Duplicate LUN overwrite rejected
    assert not c.post("/api/v1/trainee/hosts/map-lun", json={"port_id": "CL1-A", "host_group_id": 0, "lun_id": 0, "ldev_id": 11}).json()["success"]
    # Unknown LDEV rejected
    assert not c.post("/api/v1/trainee/hosts/map-lun", json={"port_id": "CL1-A", "host_group_id": 0, "lun_id": 9, "ldev_id": 9999}).json()["success"]

    # Valid map & unmap updates LDEV num_ports
    assert c.post("/api/v1/trainee/hosts/map-lun", json={"port_id": "CL1-A", "host_group_id": 0, "lun_id": 9, "ldev_id": 10}).json()["success"]
    assert [l for l in c.get("/api/v1/trainee/storage").json()["ldevs"] if l["ldev_id"] == 10][0]["num_ports"] == 1
    assert c.post("/api/v1/trainee/hosts/unmap-lun", json={"port_id": "CL1-A", "host_group_id": 0, "lun_id": 9}).json()["success"]
    assert [l for l in c.get("/api/v1/trainee/storage").json()["ldevs"] if l["ldev_id"] == 10][0]["num_ports"] == 0


# ─── Cross-Subsystem Propagation, Auth, Snapshot, WS ────────────────────────

def test_fru_propagation_and_recovery(qa_env):
    c, _ = qa_env
    rem = c.post("/api/v1/trainee/hardware/fru", json={"component_id": "DRV-00-00", "action": "REMOVE"}).json()
    assert rem["success"] and rem["status"] == "UNINSTALLED"
    assert c.get("/api/v1/trainee/storage").json()["parity_groups"][0]["status"] == "DEGRADED"
    assert c.get("/api/v1/trainee/monitoring").json()["hardware"]["status"] == "CRITICAL"
    assert any("DRV-00-00" in a["resource_id"] for a in c.get("/api/v1/trainee/alerts").json())

    ins = c.post("/api/v1/trainee/hardware/fru", json={"component_id": "DRV-00-00", "action": "INSERT"}).json()
    assert ins["success"] and ins["status"] == "NORMAL"
    assert c.get("/api/v1/trainee/storage").json()["parity_groups"][0]["status"] == "NORMAL"
    assert c.get("/api/v1/trainee/monitoring").json()["hardware"]["status"] == "NORMAL"


def test_fault_engine_real_count_and_auth_and_ws(qa_env):
    c, _ = qa_env
    # Auth rejects wrong password
    assert c.post("/v1/objects/storages/900001/sessions", json={"userId": "admin", "password": "bad"}).status_code == 401
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom -login admin bad"}).json()["exit_code"] != 0

    # Brocade switchshow clean WWN format
    sw = c.post("/api/v1/trainee/cci/exec", json={"command": "switchshow"}).json()["stdout"]
    assert "::" not in sw and "50:06:0e:80:12:34:56:00" in sw

    # Fault active_faults_count is real
    f = c.post("/sim/v1/faults", json={"faultType": "CONTROLLER_FAILURE", "targetType": "CONTROLLER", "targetId": "NODE-1"}).json()
    assert c.get("/api/v1/trainee/monitoring").json()["active_faults_count"] == 1
    c.post(f"/sim/v1/faults/{f['faultId']}/recover", json={})
    assert c.get("/api/v1/trainee/monitoring").json()["active_faults_count"] == 0

    # Live WS /ws/events push from sync clock endpoint
    with c.websocket_connect("/ws/events") as ws:
        ready = ws.receive_json()
        assert ready["version"] == 1 and ready["event_type"] == "connection.ready"
        c.post("/sim/v1/clock/advance", json={"seconds": 5})
        evt = ws.receive_json()
        assert evt["topic"] == "simulation" and evt["event_type"] == "clock.ticked"


def test_snapshot_restore_and_concurrency(qa_env):
    c, _ = qa_env
    snap = c.post("/sim/v1/snapshots", json={"snapshotId": "QA-SNAP", "description": "baseline"}).json()
    base_count = len(c.get("/api/v1/trainee/storage").json()["ldevs"])

    def add_one(i):
        return c.post("/api/v1/trainee/cci/exec", json={"command": f"raidcom add ldev -ldev_id 0x{0x400 + i:04X} -pool_id 0 -capacity 5G"}).json()["exit_code"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        codes = list(ex.map(add_one, range(10)))
    assert all(code == 0 for code in codes)
    assert len(c.get("/api/v1/trainee/storage").json()["ldevs"]) == base_count + 10

    assert c.post("/sim/v1/snapshots/restore", json={"snapshotData": snap}).status_code == 200
    assert len(c.get("/api/v1/trainee/storage").json()["ldevs"]) == base_count
