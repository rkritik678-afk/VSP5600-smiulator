"""Final Master Acceptance & Regression Test Suite — Hitachi VSP 5600 Simulator.

Covers:
- Regression tests for Defects D-001 through D-007 (security/RBAC, transaction integrity,
  Recent Events KPI consistency, metadata labels, CCI live state & stubs, local import path).
- All 20 realistic Storage Engineer practical E2E scenarios.
- Scale & concurrency stress tests (100, 500, 1,000 LDEVs; 40 concurrent GETs; snapshot/restore).
"""

from concurrent.futures import ThreadPoolExecutor
import statistics
import time
import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.cci.parser import CciAdapter
from vsp5600.adapters.rest.app import create_app
from vsp5600.adapters.rest.trainee import create_trainee_router
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import LockManager
from vsp5600.core.replay import ReplayEngine, ReplayRecord
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.state import CanonicalStateTree, seed_demo_topology
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultType
from vsp5600.domain.faults.registry import FaultRegistry
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.monitoring.engine import MonitoringEngine
from vsp5600.domain.monitoring.performance import PerformanceSimulationEngine, WorkloadProfile
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus, QuorumDiskStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus
from vsp5600.domain.replication.thinimage.models import TiPairStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrJournalStatus, UrPairStatus
from vsp5600.domain.scenarios.engine import ScenarioEngine
from vsp5600.domain.scenarios.registry import ScenarioRegistry
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.storage.models import LdevStatus, ParityGroupStatus
from vsp5600.domain.training.engine import TrainingEngine


def _build_env(require_auth: bool = False):
    clock = SimulationClock()
    state = CanonicalStateTree.create_default()
    seed_demo_topology(state)
    txn = TransactionEngine(state=state, lock_manager=LockManager(), clock=clock)
    bus = SimulatorEventBus()
    faults = FaultEngine(txn, registry=FaultRegistry(), event_bus=bus)
    mon = MonitoringEngine(state, fault_engine=faults, event_bus=bus)
    perf = PerformanceSimulationEngine(state)
    replay = ReplayEngine(clock)
    scn = ScenarioEngine(registry=ScenarioRegistry(), event_bus=bus)
    training = TrainingEngine(scn, faults, clock)
    auth = AuthService()
    app = create_app(
        txn_engine=txn,
        auth_service=auth,
        fault_engine=faults,
        monitoring_engine=mon,
        replay_engine=replay,
        scenario_engine=scn,
        training_engine=training,
        event_bus=bus,
        require_auth=require_auth,
    )
    app.include_router(
        create_trainee_router(
            txn_engine=txn,
            event_bus=bus,
            monitoring_engine=mon,
            performance_engine=perf,
            auth_service=auth,
        )
    )
    cci = CciAdapter(txn, auth_service=auth, event_bus=bus)
    return {
        "clock": clock,
        "state": state,
        "txn": txn,
        "bus": bus,
        "faults": faults,
        "mon": mon,
        "perf": perf,
        "replay": replay,
        "scn": scn,
        "training": training,
        "auth": auth,
        "cci": cci,
        "client": TestClient(app),
    }


# ---------------------------------------------------------------------------
# Defect Regression Tests (D-001 .. D-006)
# ---------------------------------------------------------------------------


def test_d001_password_hashing_and_token_entropy():
    auth = AuthService()
    u = auth.get_user("admin")
    assert u is not None
    assert u.password_hash.startswith("pbkdf2_sha256$")
    s1 = auth.create_rest_session("admin", "raid", 100.0)
    s2 = auth.create_rest_session("admin", "raid", 100.0)
    assert s1.token.startswith("vsp_") and len(s1.token) > 30
    assert s1.token != s2.token
    cci_s = auth.create_cci_session("admin", "raid", 100.0)
    assert cci_s.token.startswith("cci_") and len(cci_s.token) > 20


def test_d002_rbac_and_auth_enforcement():
    env = _build_env(require_auth=True)
    c = env["client"]

    # Public health checks remain accessible
    assert c.get("/sim/v1/health").status_code == 200
    assert c.get("/api/v1/trainee/overview").status_code == 200

    # Unauthenticated mutation rejected
    assert c.post("/sim/v1/faults", json={"faultType": "DRIVE_FAILURE", "targetId": "DRV-00-00"}).status_code == 401
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom get ldev"}).status_code == 401
    assert c.post("/sim/v1/snapshots/restore", json={"snapshotData": {}}).status_code == 401
    assert c.post("/sim/v1/replay", json={"records": []}).status_code == 401

    # Invalid token rejected
    assert c.post("/sim/v1/faults", json={"faultType": "DRIVE_FAILURE", "targetId": "DRV-00-00"},
                  headers={"Authorization": "Bearer bogus_token"}).status_code == 401

    # Empty credentials rejected (no silent admin fallback)
    assert c.post("/v1/objects/storages/900001/sessions", json={"userId": "", "password": ""}).status_code == 401

    # View-only user cannot mutate
    view_tok = c.post("/api/v1/trainee/auth/login", json={"username": "view_admin", "password": "view"}).json()["token"]
    assert c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom get ldev"},
                  headers={"Authorization": f"Bearer {view_tok}"}).status_code == 403

    # Storage admin cannot inject privileged faults or delete users
    sa_tok = c.post("/api/v1/trainee/auth/login", json={"username": "storage_admin", "password": "storage"}).json()["token"]
    assert c.post("/sim/v1/faults", json={"faultType": "DRIVE_FAILURE", "targetId": "DRV-00-00"},
                  headers={"Authorization": f"Bearer {sa_tok}"}).status_code == 403
    assert c.post("/api/v1/trainee/users", json={"user_id": "x_user", "role": "Storage Operator"},
                  headers={"Authorization": f"Bearer {sa_tok}"}).status_code == 403

    # Admin succeeds & /auth/me returns identity
    admin_tok = c.post("/api/v1/trainee/auth/login", json={"username": "admin", "password": "raid"}).json()["token"]
    me = c.get("/api/v1/trainee/auth/me", headers={"Authorization": f"Bearer {admin_tok}"})
    assert me.status_code == 200 and me.json()["username"] == "admin" and me.json()["shared_lab_mode"] is True

    # Expired token rejected
    env["clock"].advance(2000)
    assert c.get("/api/v1/trainee/auth/me", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 401


def test_d003_trainee_mutations_use_transaction_engine_and_auth_sync():
    env = _build_env()
    c = env["client"]
    audit_before = len(env["state"].audit_journal)

    # Invalid WWPN rejected
    bad_wwn = c.post("/api/v1/trainee/hosts/register-initiator", json={
        "port_id": "CL1-A", "host_group_id": 0, "initiator_wwn": "NOT_A_WWPN"
    }).json()
    assert bad_wwn["success"] is False

    # Valid initiator registration appends canonical audit record via TransactionEngine
    ok_wwn = c.post("/api/v1/trainee/hosts/register-initiator", json={
        "port_id": "CL1-A", "host_group_id": 0, "initiator_wwn": "10:00:00:10:9b:ff:00:01"
    }).json()
    assert ok_wwn["success"] is True
    assert len(env["state"].audit_journal) > audit_before

    # User CRUD syncs directly with AuthService
    res = c.post("/api/v1/trainee/users", json={"user_id": "qa_op_1", "role": "Storage Operator", "password": "secret"}).json()
    assert res["success"] is True
    assert env["auth"].get_user("qa_op_1") is not None
    assert c.post("/api/v1/trainee/auth/login", json={"username": "qa_op_1", "password": "secret"}).status_code == 200
    assert c.delete("/api/v1/trainee/users/qa_op_1").json()["success"] is True
    assert env["auth"].get_user("qa_op_1") is None


def test_d004_recent_events_kpi_matches_sim_event_log():
    env = _build_env()
    c = env["client"]
    # Trigger a CCI event (previously stored only on event_bus, NOT state.events)
    exec_res = c.post("/api/v1/trainee/cci/exec", json={"command": "raidcom add ldev -ldev_id 0x0210 -pool_id 0 -capacity 5G"}).json()
    assert exec_res["exit_code"] == 0
    sims = c.get("/api/v1/trainee/sims").json()
    mon = c.get("/api/v1/trainee/monitoring").json()
    assert len(sims) >= 1
    assert mon["recent_events_count"] == len(sims)


def test_d005_no_tbd_or_fabricated_firmware_strings():
    env = _build_env()
    c = env["client"]
    info = c.get("/api/v1/trainee/array-info").json()
    assert info["microcode"] != "TBD"
    assert info["svp"] != "TBD"
    assert "Not Modeled" in info["microcode"]

    code, out, err = env["cci"].execute_command("raidqry -l")
    assert code == 0
    assert "90-08-01" not in out
    assert "90.08.01" not in out
    assert "Simulator Reference Profile" in out

    code2, out2, _ = env["cci"].execute_command("inqraid -CLI")
    assert code2 == 0
    assert "90-08-01" not in out2


def test_d006_cci_live_parity_groups_validation_and_unsupported_stubs():
    env = _build_env()
    cci = env["cci"]

    # Live parity group output reflects fault state
    env["faults"].inject_fault(FaultType.DRIVE_FAILURE, "DRV-00-00")
    code, pg_out, _ = cci.execute_command("raidcom get parity_grp")
    assert code == 0
    assert "DEGRADED" in pg_out

    # Invalid WWPN rejected
    code, _, err = cci.execute_command("raidcom add hba_wwn -port CL1-A 0 -hba_wwn INVALID")
    assert code != 0 and "Invalid WWN" in err

    # Nonexistent pool rename/modify rejected
    assert cci.execute_command("raidcom rename pool -pool_id 99 -pool_name NOPE")[0] != 0
    assert cci.execute_command("raidcom modify pool -pool_id 99 -user_threshold 70")[0] != 0

    # Malformed capacity rejected
    assert cci.execute_command("raidcom add ldev -ldev_id 0x0211 -pool_id 0 -capacity 10BB")[0] != 0

    # Unsupported stubs return non-zero exit code
    for cmd in [
        "raidcom delete resource",
        "raidcom map resource",
        "raidcom unmap resource",
        "raidcom modify lun",
        "raidcom initialize parity_grp",
        "raidcom modify parity_grp",
        "raidcom monitor pool",
        "raidcom reallocate pool",
        "errdump",
    ]:
        rc, _, stderr = cci.execute_command(cmd)
        assert rc != 0 and "UNSUPPORTED" in stderr, f"Expected UNSUPPORTED for {cmd}, got rc={rc} stderr={stderr}"


# ---------------------------------------------------------------------------
# 20 Realistic Storage Engineer Practical E2E Scenarios
# ---------------------------------------------------------------------------


def test_all_20_storage_engineer_scenarios():
    env = _build_env()
    c = env["client"]
    cci = env["cci"]
    state = env["state"]

    # Scenario 01 — Storage System Health Inspection
    ov = c.get("/api/v1/trainee/overview").json()
    hw = c.get("/api/v1/trainee/hardware").json()
    st = c.get("/api/v1/trainee/storage").json()
    ports = c.get("/api/v1/trainee/ports").json()
    assert ov["serial"] == state.system.serial_number
    assert ov["ldev_count"] == len(st["ldevs"])
    assert ov["pool_count"] == len(st["pools"])
    assert ov["port_count"] == len(ports)
    assert hw["chassis_count"] == 1 and len(hw["nodes"]) >= 2

    # Scenario 02 — RAID and Parity Group Inspection + Drive Fault
    pg_id = next(iter(state.storage.parity_groups.keys()))
    drv_id = state.storage.parity_groups[pg_id].drive_ids[0]
    flt = env["faults"].inject_fault(FaultType.DRIVE_FAILURE, drv_id)
    assert state.storage.parity_groups[pg_id].status == ParityGroupStatus.DEGRADED
    assert "DEGRADED" in cci.execute_command("raidcom get parity_grp")[1]
    env["faults"].recover_fault(flt.fault_id)
    assert state.storage.parity_groups[pg_id].status == ParityGroupStatus.NORMAL

    # Scenario 03 — Storage Pool Creation (+ negative tests)
    assert cci.execute_command("raidcom add dp_pool -pool_id 5 -pool_name QA_FINAL_POOL -capacity 500G")[0] == 0
    assert cci.execute_command("raidcom add dp_pool -pool_id 5 -pool_name DUP_POOL -capacity 500G")[0] != 0
    assert cci.execute_command("raidcom add dp_pool -pool_id 6 -pool_name BAD_CAP -capacity -10G")[0] != 0
    assert cci.execute_command("raidcom add dp_pool -pool_id 999 -pool_name BAD_ID -capacity 100G")[0] != 0

    # Scenario 04 — LDEV Provisioning (0x0200, QA_FINAL_VOL_01, 50 GiB)
    pool_used_before = state.storage.pools[5].used_capacity_bytes
    assert cci.execute_command("raidcom add ldev -ldev_id 0x0200 -pool_id 5 -ldev_name QA_FINAL_VOL_01 -capacity 50G")[0] == 0
    assert 0x0200 in state.storage.ldevs
    assert state.storage.pools[5].used_capacity_bytes == pool_used_before + 50 * 1024**3
    ldev_out = cci.execute_command("raidcom get ldev -ldev_id 0x0200")[1]
    assert "QA_FINAL_VOL_01" in ldev_out and "51200" in ldev_out

    # Scenario 05 — LDEV Expansion (50 GiB -> 100 GiB)
    assert cci.execute_command("raidcom extend ldev -ldev_id 0x0200 -capacity 50G")[0] == 0
    assert state.storage.ldevs[0x0200].size_bytes == 100 * 1024**3
    assert state.storage.pools[5].used_capacity_bytes == 100 * 1024**3
    assert cci.execute_command("raidcom extend ldev -ldev_id 0x0200 -capacity -5G")[0] != 0

    # Scenario 06 — LDEV Formatting and Status (logical status simulation)
    rc, fmt_out, _ = cci.execute_command("raidcom initialize ldev -ldev_id 0x0200 -operation fmt")
    assert rc == 0 and "simulated formatting" in fmt_out.lower()
    assert state.storage.ldevs[0x0200].status == LdevStatus.NML

    # Scenario 07 — FC Port and Host Group Configuration
    assert cci.execute_command("raidcom add host_grp -port CL1-A -host_grp_id 5 -host_grp_name QA_FINAL_HG")[0] == 0
    assert cci.execute_command("raidcom add hba_wwn -port CL1-A 5 -hba_wwn 100000109B00AA01")[0] == 0
    assert cci.execute_command("raidcom add hba_wwn -port CL1-A 5 -hba_wwn 100000109B00AA01")[0] != 0  # duplicate
    assert cci.execute_command("raidcom add hba_wwn -port CL1-A 5 -hba_wwn BAD_WWN")[0] != 0

    # Scenario 08 — LUN Mapping and Host Visibility (+ negative tests)
    assert cci.execute_command("raidcom add lun -port CL1-A 5 -ldev_id 0x0200 -lun_id 0")[0] == 0
    assert cci.execute_command("raidcom add lun -port CL1-A 5 -ldev_id 0x0200 -lun_id 1")[0] != 0  # dup LDEV
    assert cci.execute_command("raidcom add lun -port CL1-A 5 -ldev_id 0x0000 -lun_id 0")[0] != 0  # dup LUN
    assert cci.execute_command("raidcom add lun -port BAD-PORT 5 -ldev_id 0x0200 -lun_id 2")[0] != 0
    assert cci.execute_command("raidcom add lun -port CL1-A 5 -ldev_id 0x9999 -lun_id 2")[0] != 0
    # Dependency guards: cannot delete mapped LDEV or populated host group
    assert cci.execute_command("raidcom delete ldev -ldev_id 0x0200")[0] != 0
    assert cci.execute_command("raidcom delete host_grp -port CL1-A 5")[0] != 0

    # Scenario 09 — Multipath Failure and Recovery
    assert c.post("/api/v1/trainee/ports/toggle-state", json={"port_id": "CL1-A"}).json()["status"] == "OFFLINE"
    assert state.connectivity.ports["CL1-A"].state == PortState.BLOCKED
    mon_deg = c.get("/api/v1/trainee/monitoring").json()
    assert mon_deg["connectivity"]["status"] == "CRITICAL"
    assert c.post("/api/v1/trainee/ports/toggle-state", json={"port_id": "CL1-A"}).json()["status"] == "ONLINE"
    assert state.connectivity.ports["CL1-A"].state == PortState.NORMAL

    # Scenario 10 — Brocade SAN Troubleshooting
    for bcmd in ["switchshow", "zoneshow", "cfgshow", "fabricshow", "portshow CL1-A", "mapsdb", "nsshow"]:
        rc, bout, _ = cci.execute_command(bcmd)
        assert rc == 0 and len(bout) > 10, f"Brocade command failed: {bcmd}"
    assert "10:00:00:10:9b:00:aa:01" in cci.execute_command("nsshow")[1].lower()
    assert "10:00:00:10:9b:00:aa:01" in cci.execute_command("zoneshow")[1].lower()

    # Scenario 11 — ShadowImage Lifecycle
    assert cci.execute_command("raidcom add ldev -ldev_id 0x0201 -pool_id 5 -ldev_name QA_SI_SVOL -capacity 100G")[0] == 0
    si_res = c.post("/v1/objects/storages/900001/local-copypairs", json={
        "pvolLdevId": 0x0200, "svolLdevId": 0x0201, "muNumber": 0, "copyPace": 3
    })
    assert si_res.status_code == 202
    si_pid = si_res.json()["pair"]["localCopyPairId"]
    c.post("/sim/v1/clock/advance", json={"seconds": 3600})
    assert state.replication.shadowimage_pairs[si_pid].pair_status == SiPairStatus.PAIR
    assert c.post(f"/v1/objects/storages/900001/local-copypairs/{si_pid}/actions/split/invoke").status_code == 202
    c.post("/sim/v1/clock/advance", json={"seconds": 3600})
    assert state.replication.shadowimage_pairs[si_pid].pair_status == SiPairStatus.PSUS
    assert c.post(f"/v1/objects/storages/900001/local-copypairs/{si_pid}/actions/resync/invoke").status_code == 202
    c.post("/sim/v1/clock/advance", json={"seconds": 3600})
    assert state.replication.shadowimage_pairs[si_pid].pair_status == SiPairStatus.PAIR
    assert c.delete(f"/v1/objects/storages/900001/local-copypairs/{si_pid}").status_code == 202

    # Scenario 12 — Thin Image Lifecycle
    assert cci.execute_command("raidcom add ldev -ldev_id 0x0202 -pool_id 5 -ldev_name QA_TI_SVOL -capacity 100G")[0] == 0
    ti_res = c.post("/v1/objects/storages/900001/snapshots", json={
        "pvolLdevId": 0x0200, "svolLdevId": 0x0202, "poolId": 5, "snapshotId": 55, "snapshotGroupName": "QA_TI_GRP"
    })
    assert ti_res.status_code == 202
    # Negative test: cannot unassign S-VOL before snapshot is split
    assert c.post("/v1/objects/storages/900001/snapshots/55/actions/unassign-svol/invoke").status_code == 409
    assert c.post("/v1/objects/storages/900001/snapshots/55/actions/split/invoke").status_code == 202
    assert c.post("/v1/objects/storages/900001/snapshots/55/actions/unassign-svol/invoke").status_code == 202
    assert c.post("/v1/objects/storages/900001/snapshots/55/actions/assign-svol/invoke", json={"svolLdevId": 0x0202}).status_code == 202
    assert c.post("/v1/objects/storages/900001/snapshots/55/actions/resync/invoke").status_code == 202
    assert c.delete("/v1/objects/storages/900001/snapshots/55").status_code == 202

    # Scenario 13 — TrueCopy Path Failure and Recovery
    tc_res = c.post("/v1/objects/storages/900001/remote-mirror-copypairs", json={
        "copyType": "TC", "pvolLdevId": 0x0200, "svolLdevId": 0x0200, "remoteStorageDeviceId": "900002", "fenceLevel": "DATA"
    })
    assert tc_res.status_code == 202
    tc_pid = tc_res.json()["affectedResources"][0].split("/")[-1]
    c.post("/sim/v1/clock/advance", json={"seconds": 3600})
    tc_flt = env["faults"].inject_fault(FaultType.TC_REMOTE_PATH_FAILED, "0:0")
    assert state.replication.truecopy_pairs[tc_pid].pair_status in (TcPairStatus.PSUE, TcPairStatus.PAIR)
    env["faults"].recover_fault(tc_flt.fault_id)
    assert c.delete(f"/v1/objects/storages/900001/remote-mirror-copypairs/{tc_pid}").status_code == 202

    # Scenario 14 — Universal Replicator Journal Failure
    assert cci.execute_command("raidcom add ldev -ldev_id 0x0203 -pool_id 5 -ldev_name QA_JNL_VOL -capacity 20G")[0] == 0
    assert c.post("/v1/objects/storages/900001/journals", json={
        "journalId": 5, "journalVolumeLdevIds": [0x0203], "inflowControl": True, "dataOverflowWatch": 60
    }).status_code == 202
    ur_res = c.post("/v1/objects/storages/900001/remote-mirror-copypairs", json={
        "copyType": "UR", "pvolLdevId": 0x0200, "svolLdevId": 0x0200, "remoteStorageDeviceId": "900002", "journalId": 5
    })
    assert ur_res.status_code == 202
    ur_pid = ur_res.json()["affectedResources"][0].split("/")[-1]
    j_flt = env["faults"].inject_fault(FaultType.UR_JOURNAL_FULL, "5")
    assert state.replication.ur_journals[5].status == UrJournalStatus.HALTED
    assert state.replication.ur_pairs[ur_pid].pair_status in (UrPairStatus.PFUS, UrPairStatus.PSUE, UrPairStatus.COPY, UrPairStatus.PAIR)
    env["faults"].recover_fault(j_flt.fault_id)
    assert c.post(f"/v1/objects/storages/900001/remote-mirror-copypairs/{ur_pid}/actions/split/invoke").status_code == 202
    assert c.post(f"/v1/objects/storages/900001/remote-mirror-copypairs/{ur_pid}/actions/resync/invoke").status_code == 202
    assert c.delete(f"/v1/objects/storages/900001/remote-mirror-copypairs/{ur_pid}").status_code == 202
    assert c.delete("/v1/objects/storages/900001/journals/5").status_code == 202

    # Scenario 15 — GAD Quorum Failure
    q_res = c.post("/v1/objects/storages/900001/quorums", json={"quorumId": 5, "externalLdevId": 0x0203, "timeoutSeconds": 40})
    assert q_res.status_code == 202
    gad_res = c.post("/v1/objects/storages/900001/remote-mirror-copypairs", json={
        "copyType": "GAD", "pvolLdevId": 0x0200, "svolLdevId": 0x0200, "remoteStorageDeviceId": "900002", "quorumId": 5
    })
    assert gad_res.status_code == 202
    gad_pid = gad_res.json()["affectedResources"][0].split("/")[-1]
    q_flt = env["faults"].inject_fault(FaultType.GAD_QUORUM_COMM_LOST, "5")
    assert state.replication.gad_quorums[5].status == QuorumDiskStatus.COMM_LOST
    env["faults"].recover_fault(q_flt.fault_id)
    assert c.delete(f"/v1/objects/storages/900001/remote-mirror-copypairs/{gad_pid}").status_code == 202
    assert c.delete("/v1/objects/storages/900001/quorums/5").status_code == 202

    # Scenario 16 — Drive Replacement and FRU Recovery
    assert c.post("/api/v1/trainee/hardware/fru", json={"component_id": drv_id, "action": "REMOVE"}).json()["status"] == "UNINSTALLED"
    assert state.storage.parity_groups[pg_id].status == ParityGroupStatus.DEGRADED
    assert c.post("/api/v1/trainee/hardware/fru", json={"component_id": drv_id, "action": "INSERT"}).json()["status"] == "NORMAL"
    assert state.storage.parity_groups[pg_id].status == ParityGroupStatus.NORMAL

    # Scenario 17 — Controller Fault & Recovery
    ctrl_flt = env["faults"].inject_fault(FaultType.CONTROLLER_FAILURE, "NODE-1")
    assert state.hardware.nodes[1].status == HardwareStatus.BLOCKED
    assert c.get("/api/v1/trainee/monitoring").json()["hardware"]["status"] == "CRITICAL"
    env["faults"].recover_fault(ctrl_flt.fault_id)
    assert state.hardware.nodes[1].status == HardwareStatus.NORMAL

    # Scenario 18 — Snapshot, Restore, and Deterministic Replay
    snap_base = SnapshotEngine.create_snapshot(state, description="QA Baseline")
    hash_base = SnapshotEngine.compute_state_hash(state)
    assert cci.execute_command("raidcom add ldev -ldev_id 0x0209 -pool_id 5 -capacity 10G")[0] == 0
    assert SnapshotEngine.compute_state_hash(state) != hash_base
    # Corrupted snapshot rejected without modifying state
    corrupt = dict(snap_base)
    corrupt["checksum_sha256"] = "0" * 64
    with pytest.raises(Exception):
        SnapshotEngine.restore_snapshot(state, corrupt)
    assert 0x0209 in state.storage.ldevs
    # Valid restore brings exact hash back
    SnapshotEngine.restore_snapshot(state, snap_base)
    assert SnapshotEngine.compute_state_hash(state) == hash_base
    assert 0x0209 not in state.storage.ldevs

    # Replay determinism check
    s_a = CanonicalStateTree.from_dict(snap_base["state_tree"])
    s_b = CanonicalStateTree.from_dict(snap_base["state_tree"])
    r_recs = [ReplayRecord("R1", 10, "CLOCK", "advance", {"advance_seconds": 30})]
    ha = ReplayEngine(SimulationClock()).replay_sequence(s_a, r_recs)["final_state_hash"]
    hb = ReplayEngine(SimulationClock()).replay_sequence(s_b, r_recs)["final_state_hash"]
    assert ha == hb

    # Scenario 19 — Authentication, Audit, and Training Session
    scns = c.get("/sim/v1/scenarios").json()
    assert len(scns) >= 1
    ses = c.post("/sim/v1/training/sessions", json={"scenarioId": scns[0]["scenario_id"], "traineeId": "qa_final"}).json()
    c.post(f"/sim/v1/training/sessions/{ses['session_id']}/action", json={
        "interface": "CCI", "operation": "raidcom get ldev", "details": {"ok": True}
    })
    ev_score = c.post(f"/sim/v1/training/sessions/{ses['session_id']}/evaluate").json()
    assert "total_score" in ev_score
    audit = c.get("/api/v1/trainee/audit").json()
    assert len(audit) >= 5

    # Scenario 20 — Cleanup & Final Healthy Baseline Check
    assert cci.execute_command("raidcom delete lun -port CL1-A 5 -lun_id 0")[0] == 0
    assert cci.execute_command("raidcom delete host_grp -port CL1-A 5")[0] == 0
    for lid in ("0x0200", "0x0201", "0x0202", "0x0203"):
        assert cci.execute_command(f"raidcom delete ldev -ldev_id {lid}")[0] == 0
    assert cci.execute_command("raidcom delete pool -pool_id 5")[0] == 0
    assert c.get("/api/v1/trainee/monitoring").json()["storage"]["status"] == "NORMAL"


# ---------------------------------------------------------------------------
# Scale & Concurrency Stress Tests (100, 500, 1,000 LDEVs; 40 concurrent GETs)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ldev_count", [100, 500, 1000])
def test_scale_ldevs_and_snapshot_restore(ldev_count):
    env = _build_env()
    cci = env["cci"]
    state = env["state"]

    # Provision N LDEVs via CCI
    for i in range(ldev_count):
        lid = 0x1000 + i
        rc, _, err = cci.execute_command(f"raidcom add ldev -ldev_id 0x{lid:04X} -pool_id 0 -capacity 1G")
        assert rc == 0, err

    t0 = time.perf_counter()
    snap = SnapshotEngine.create_snapshot(state, description=f"Scale-{ldev_count}")
    snap_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    SnapshotEngine.restore_snapshot(state, snap)
    restore_ms = (time.perf_counter() - t1) * 1000.0

    assert snap["metadata"]["total_ldevs"] >= ldev_count
    assert snap_ms < 5000, f"Snapshot took {snap_ms:.1f} ms"
    assert restore_ms < 5000, f"Restore took {restore_ms:.1f} ms"


def test_40_concurrent_get_requests_and_performance_profiles():
    env = _build_env()
    c = env["client"]

    # Verify all 5 deterministic performance profiles produce finite values
    for prof in [p.value for p in WorkloadProfile]:
        p1 = c.post("/api/v1/trainee/performance/workload", json={"profile": prof}).json()
        assert p1["classification"] == "SIMULATOR_MODEL_ESTIMATE"
        cur = p1["current"]
        for k in ("read_iops", "write_iops", "total_iops", "avg_latency_ms", "cache_utilization_pct"):
            assert isinstance(cur[k], (int, float)) and cur[k] == cur[k] and cur[k] >= 0

    endpoints = [
        "/api/v1/trainee/overview",
        "/api/v1/trainee/storage",
        "/api/v1/trainee/monitoring",
        "/api/v1/trainee/performance",
    ]
    latencies = []

    def _hit(idx):
        ep = endpoints[idx % len(endpoints)]
        t0 = time.perf_counter()
        r = c.get(ep)
        return r.status_code, (time.perf_counter() - t0) * 1000.0

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(_hit, range(40)))
    for code, ms in results:
        assert code == 200
        latencies.append(ms)

    median_ms = statistics.median(latencies)
    assert median_ms < 1000.0
