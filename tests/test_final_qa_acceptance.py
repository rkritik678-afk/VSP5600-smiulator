"""Final QA Acceptance, Functional Realism, 20 Practical Scenarios & Stress Tests.

Covers:
- Phase 2: Fixed replication stubs (local-copygroups, remote-storages, TI assign/unassign/resync)
- Phase 3: Unified Brocade FOS fabric consistency & unsupported command handling
- Phase 4: Deterministic performance simulation (all workloads, reproducibility, fault impact, bounds)
- Phase 5 & 6: All 20 Storage Engineer practical end-to-end scenarios
- Phase 7: Snapshot, atomic restore, corrupt/invalid rejection, deterministic replay
- Phase 10: Authentication, session expiration, 64-session limit, multi-user state check
- Phase 11: Negative testing across all modules
- Phase 12: Measured scaling & stress tests (100, 500, 1000 LDEVs, concurrency, snapshots)
"""

import concurrent.futures
import copy
import time
import tracemalloc
import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.rest.app import create_app
from vsp5600.adapters.rest.trainee import create_trainee_router
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import LockManager
from vsp5600.core.replay import ReplayEngine, ReplayRecord
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.state import CanonicalStateTree, seed_demo_topology
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultType
from vsp5600.domain.faults.registry import FaultRegistry
from vsp5600.domain.monitoring.engine import MonitoringEngine
from vsp5600.domain.monitoring.performance import PerformanceSimulationEngine, WorkloadProfile
from vsp5600.domain.replication.common.models import RemotePathStatus
from vsp5600.domain.replication.gad.models import GadIoMode, QuorumDiskStatus
from vsp5600.domain.replication.thinimage.models import TiPairStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrJournalStatus, UrPairStatus
from vsp5600.domain.scenarios.engine import ScenarioEngine
from vsp5600.domain.scenarios.registry import ScenarioRegistry
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.services.job_service import JobService
from vsp5600.domain.storage.models import LdevStatus, ParityGroupStatus
from vsp5600.domain.training.engine import TrainingEngine


@pytest.fixture
def env():
    clock = SimulationClock()
    state = CanonicalStateTree.create_default()
    seed_demo_topology(state)
    txn = TransactionEngine(state=state, lock_manager=LockManager(), clock=clock)
    bus = SimulatorEventBus()
    faults = FaultEngine(txn, registry=FaultRegistry(), event_bus=bus)
    monitoring = MonitoringEngine(state, fault_engine=faults)
    perf = PerformanceSimulationEngine(state)
    replay = ReplayEngine(clock)
    scenarios = ScenarioEngine(registry=ScenarioRegistry(), event_bus=bus)
    training = TrainingEngine(scenarios, faults, clock)
    auth = AuthService()
    app = create_app(
        txn_engine=txn,
        auth_service=auth,
        job_service=JobService(),
        fault_engine=faults,
        monitoring_engine=monitoring,
        replay_engine=replay,
        scenario_engine=scenarios,
        training_engine=training,
        event_bus=bus,
    )
    app.include_router(
        create_trainee_router(
            txn_engine=txn,
            event_bus=bus,
            monitoring_engine=monitoring,
            performance_engine=perf,
        )
    )
    return {
        "client": TestClient(app),
        "state": state,
        "txn": txn,
        "clock": clock,
        "faults": faults,
        "monitoring": monitoring,
        "perf": perf,
        "replay": replay,
        "auth": auth,
        "bus": bus,
    }


def _cci(c: TestClient, cmd: str) -> dict:
    return c.post("/api/v1/trainee/cci/exec", json={"command": cmd}).json()


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 2 — FIXED REPLICATION STUBS
# ═══════════════════════════════════════════════════════════════════════════

def test_phase2_local_copygroups_full_lifecycle(env):
    c = env["client"]
    # Create LDEVs 0x0020 & 0x0021 and an SI pair in group CG_TEST
    assert _cci(c, "raidcom add ldev -ldev_id 0x0020 -pool_id 0 -capacity 10G")["exit_code"] == 0
    assert _cci(c, "raidcom add ldev -ldev_id 0x0021 -pool_id 0 -capacity 10G")["exit_code"] == 0
    # Create SI pair with ctg_id=12
    p = c.post("/v1/objects/storages/900001/local-copypairs", json={
        "pvolLdevId": 0x20, "svolLdevId": 0x21, "muNumber": 0, "consistencyGroupId": 12
    })
    assert p.status_code == 202
    # Advance clock so initial copy finishes -> PAIR
    c.post("/sim/v1/clock/advance", json={"seconds": 400})

    # Create local copygroup attached to CTG 12
    cg_res = c.post("/v1/objects/storages/900001/local-copygroups", json={
        "copyGroupName": "CG_APP_12", "consistencyGroupId": 12
    })
    assert cg_res.status_code == 202
    body = cg_res.json()
    assert body["copyGroup"]["copyGroupName"] == "CG_APP_12"
    assert body["copyGroup"]["pairCount"] == 1

    # Verify via GET REST and via CCI
    groups = c.get("/v1/objects/storages/900001/local-copygroups").json()
    assert any(g["copyGroupName"] == "CG_APP_12" and g["pairCount"] == 1 for g in groups)
    assert "CG_APP_12" in _cci(c, "raidcom get copy_grp")["stdout"]

    # Duplicate create rejected
    dup = c.post("/v1/objects/storages/900001/local-copygroups", json={
        "copyGroupName": "CG_APP_12", "consistencyGroupId": 12
    })
    assert dup.status_code >= 400

    # Split local copygroup mutates real SI pair status
    sp = c.post("/v1/objects/storages/900001/local-copygroups/SI:12/actions/split/invoke")
    assert sp.status_code == 202
    assert sp.json()["splitPairCount"] == 1
    c.post("/sim/v1/clock/advance", json={"seconds": 20})
    pair_detail = c.get("/v1/objects/storages/900001/local-copypairs/0020:0021:MU0").json()
    assert pair_detail["status"] == "PSUS"

    # Delete while active pair still belongs -> rejected
    bad_del = c.delete("/v1/objects/storages/900001/local-copygroups/SI:12")
    assert bad_del.status_code >= 400

    # Delete pair, then delete group -> succeeds
    assert c.delete("/v1/objects/storages/900001/local-copypairs/0020:0021:MU0").status_code == 202
    assert c.delete("/v1/objects/storages/900001/local-copygroups/SI:12").status_code == 202
    assert c.get("/v1/objects/storages/900001/local-copygroups").json() == []

    # Delete nonexistent -> 404
    assert c.delete("/v1/objects/storages/900001/local-copygroups/NO_SUCH_CG").status_code == 404


def test_phase2_remote_storages_crud_and_guards(env):
    c = env["client"]
    # Invalid serial rejected
    assert c.post("/v1/objects/storages/900001/remote-storages", json={
        "remoteStorageDeviceId": "BAD_ID", "model": "VSP 5600", "pathGroupId": 1
    }).status_code == 400
    # Self-serial rejected
    assert c.post("/v1/objects/storages/900001/remote-storages", json={
        "remoteStorageDeviceId": "900001", "model": "VSP 5600", "pathGroupId": 1
    }).status_code >= 400
    # Create new remote storage 900003
    r = c.post("/v1/objects/storages/900001/remote-storages", json={
        "remoteStorageDeviceId": "900003", "model": "VSP 5600H", "pathGroupId": 2
    })
    assert r.status_code == 202
    assert r.json()["remoteStorage"]["remoteStorageDeviceId"] == "900003"
    # Verify via GET and CCI
    rmts = c.get("/v1/objects/storages/900001/remote-storages").json()
    assert any(x["remoteStorageDeviceId"] == "900003" for x in rmts)
    assert "900003" in _cci(c, "raidcom get rcu")["stdout"]

    # Deleting 900002 (referenced by demo TC/UR/GAD pairs) -> rejected
    assert c.delete("/v1/objects/storages/900001/remote-storages/900002").status_code >= 400
    # Deleting 900003 (unreferenced) -> succeeds
    assert c.delete("/v1/objects/storages/900001/remote-storages/900003").status_code == 202
    rmts_after = c.get("/v1/objects/storages/900001/remote-storages").json()
    assert not any(x["remoteStorageDeviceId"] == "900003" for x in rmts_after)


def test_phase2_thinimage_unassign_assign_resync(env):
    c = env["client"]
    # Seeded snapshot #1 is PSUS (pvol=4, svol=5). Seeded snapshot #2 is PAIR (pvol=6, svol=7).
    # Create spare LDEV 0x0025 (10G) to re-assign later
    assert _cci(c, "raidcom add ldev -ldev_id 0x0025 -pool_id 0 -capacity 10G")["exit_code"] == 0

    # Cannot unassign S-VOL from active PAIR snapshot #2
    assert c.post("/v1/objects/storages/900001/snapshots/2/actions/unassign-svol/invoke").status_code >= 400

    # Unassign S-VOL from split PSUS snapshot #1 -> succeeds
    u = c.post("/v1/objects/storages/900001/snapshots/1/actions/unassign-svol/invoke")
    assert u.status_code == 202
    assert u.json()["svolLdevId"] is None
    assert c.get("/v1/objects/storages/900001/snapshots/1").json()["svolLdevId"] is None
    # Verify CCI handles null S-VOL cleanly without crashing
    snap_cli = _cci(c, "raidcom get snapshot")
    assert snap_cli["exit_code"] == 0 and "----" in snap_cli["stdout"]

    # Double unassign rejected
    assert c.post("/v1/objects/storages/900001/snapshots/1/actions/unassign-svol/invoke").status_code >= 400

    # Assign P-VOL itself as S-VOL -> rejected
    assert c.post("/v1/objects/storages/900001/snapshots/1/actions/assign-svol/invoke", json={"svolLdevId": 4}).status_code >= 400
    # Assign nonexistent LDEV -> rejected
    assert c.post("/v1/objects/storages/900001/snapshots/1/actions/assign-svol/invoke", json={"svolLdevId": 9999}).status_code >= 400
    # Assign LDEV already used by snapshot #2 -> rejected
    assert c.post("/v1/objects/storages/900001/snapshots/1/actions/assign-svol/invoke", json={"svolLdevId": 7}).status_code >= 400

    # Assign valid spare LDEV 0x0025 -> succeeds
    a = c.post("/v1/objects/storages/900001/snapshots/1/actions/assign-svol/invoke", json={"svolLdevId": 0x25})
    assert a.status_code == 202
    assert a.json()["svolLdevId"] == 0x25
    assert c.get("/v1/objects/storages/900001/snapshots/1").json()["svolLdevId"] == 0x25

    # Resync snapshot #1 (PSUS -> PAIR)
    rs = c.post("/v1/objects/storages/900001/snapshots/1/actions/resync/invoke")
    assert rs.status_code == 202
    assert rs.json()["snapshotStatus"] == "PAIR"
    assert c.get("/v1/objects/storages/900001/snapshots/1").json()["status"] == "PAIR"

    # Resync already-PAIR snapshot -> rejected
    assert c.post("/v1/objects/storages/900001/snapshots/1/actions/resync/invoke").status_code >= 400
    # Nonexistent snapshot -> 404
    assert c.post("/v1/objects/storages/900001/snapshots/999/actions/resync/invoke").status_code == 404


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 3 — BROCADE SIMULATION CONSISTENCY
# ═══════════════════════════════════════════════════════════════════════════

def test_phase3_brocade_topology_consistency_and_mutations(env):
    c = env["client"]
    # Baseline check: all commands succeed and agree
    sw = _cci(c, "switchshow")["stdout"]
    fab = _cci(c, "fabricshow")["stdout"]
    zones = _cci(c, "zoneshow")["stdout"]
    isl = _cci(c, "islshow")["stdout"]
    maps = _cci(c, "mapsdb")["stdout"]
    ns = _cci(c, "nsshow")["stdout"]
    assert "Brocade_G620_SAN_A" in sw and "Brocade_G620_SAN_A" in fab
    assert "900002" in fab and "900002" in isl
    assert "Zone_CL1A_HG0" in zones
    assert "10:00:00:10:9b:00:00:01" in zones and "10:00:00:10:9b:00:00:01" in ns
    assert "0 Bad Ports" in maps

    # Register a new initiator WWPN on CL1-A:0 -> zoneshow, alishow, nsshow immediately reflect it
    new_wwn = "100000109B0000AA"
    assert c.post("/api/v1/trainee/hosts/register-initiator", json={
        "port_id": "CL1-A", "host_group_id": 0, "initiator_wwn": new_wwn
    }).json()["success"]
    assert "10:00:00:10:9b:00:00:aa" in _cci(c, "zoneshow")["stdout"]
    assert "10:00:00:10:9b:00:00:aa" in _cci(c, "alishow")["stdout"]
    assert "10:00:00:10:9b:00:00:aa" in _cci(c, "nsshow")["stdout"]

    # Block CL1-A -> switchshow, mapsdb, porterrshow, portshow, islshow, nsshow ALL reflect offline state
    c.post("/api/v1/trainee/ports/toggle-state", json={"port_id": "CL1-A"})
    assert "Offline" in _cci(c, "switchshow")["stdout"]
    assert "1 Bad Port(s)" in _cci(c, "mapsdb")["stdout"]
    assert "Critical" in _cci(c, "mapsdb")["stdout"]
    assert "Offline" in _cci(c, "portshow CL1-A")["stdout"]
    assert "FAULTY" in _cci(c, "portshow CL1-A")["stdout"]
    assert "DOWN" in _cci(c, "islshow")["stdout"]
    assert "10:00:00:10:9b:00:00:aa" not in _cci(c, "nsshow")["stdout"]
    err_out = _cci(c, "porterrshow")["stdout"]
    assert "  0:" in err_out and "    1" in err_out  # deterministic link_fail=1

    # Power supply fault propagates to Brocade chassisshow, mapsdb, psshow, sensorshow
    env["faults"].inject_fault(FaultType.POWER_SUPPLY_FAILURE, "CHASSIS-0")
    assert "DEGRADED" in _cci(c, "chassisshow")["stdout"]
    assert "Degraded" in _cci(c, "mapsdb")["stdout"]
    assert "DEGRADED" in _cci(c, "psshow")["stdout"]
    assert "FAULTY" in _cci(c, "sensorshow")["stdout"]

    # Unsupported commands clearly report UNSUPPORTED (fabriclog is now implemented)
    for bad_cmd in ("errdump", "fabricprincipal", "slotshow"):
        res = _cci(c, bad_cmd)
        assert res["exit_code"] != 0 and "UNSUPPORTED" in res["stderr"]


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 4 — DETERMINISTIC PERFORMANCE SIMULATION
# ═══════════════════════════════════════════════════════════════════════════

def test_phase4_performance_simulation_profiles_reproducibility_and_faults(env):
    c = env["client"]
    perf: PerformanceSimulationEngine = env["perf"]

    # Determinism: identical state + workload + time => identical sample
    perf.set_workload(WorkloadProfile.MIXED)
    s1 = perf.compute_sample(100.0).to_dict()
    s2 = perf.compute_sample(100.0).to_dict()
    assert s1 == s2

    # Test all 5 workload profiles via API
    samples = {}
    for prof in ("IDLE", "READ_HEAVY", "WRITE_HEAVY", "MIXED", "HIGH_QUEUE"):
        r = c.post("/api/v1/trainee/performance/workload", json={"profile": prof})
        assert r.status_code == 200
        data = r.json()
        assert data["classification"] == "SIMULATOR_MODEL_ESTIMATE"
        samples[prof] = data["current"]

    assert samples["IDLE"]["total_iops"] < samples["MIXED"]["total_iops"]
    assert samples["READ_HEAVY"]["read_iops"] > samples["READ_HEAVY"]["write_iops"]
    assert samples["WRITE_HEAVY"]["write_iops"] > samples["WRITE_HEAVY"]["read_iops"]
    assert samples["HIGH_QUEUE"]["active_queue_depth"] == 64
    assert samples["HIGH_QUEUE"]["avg_latency_ms"] > samples["IDLE"]["avg_latency_ms"]

    # Fault impact: degrade parity group -> throughput drops, latency rises
    baseline = perf.compute_sample(100.0)
    f_drv = env["faults"].inject_fault(FaultType.DRIVE_FAILURE, "DRV-00-00")
    degraded = perf.compute_sample(100.0)
    assert degraded.total_iops < baseline.total_iops
    assert degraded.avg_latency_ms > baseline.avg_latency_ms
    assert any("DEGRADED" in d for d in degraded.degradation_factors)
    env["faults"].recover_fault(f_drv.fault_id)

    # All ports down -> IOPS collapses to 0
    for pid in list(env["state"].connectivity.ports.keys()):
        c.post("/api/v1/trainee/ports/toggle-state", json={"port_id": pid})
    zero_sample = perf.compute_sample(100.0)
    assert zero_sample.total_iops == 0.0
    assert zero_sample.total_throughput_mbps == 0.0

    # Bounded history check
    for t in range(260):
        perf.record_sample(float(t))
    assert len(perf.history) == perf.MAX_HISTORY_POINTS

    # raidar CLI returns real deterministic metrics
    ra = _cci(c, "raidar -p CL1-A")
    assert ra["exit_code"] == 0 and "Simulated deterministic estimate" in ra["stdout"]


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 6 — 20 STORAGE ENGINEER PRACTICAL SCENARIOS
# ═══════════════════════════════════════════════════════════════════════════

def test_phase6_20_storage_engineer_scenarios(env):
    c = env["client"]
    state: CanonicalStateTree = env["state"]
    faults: FaultEngine = env["faults"]

    # Scenario 01 — Create Storage Pool
    assert _cci(c, "raidcom add dp_pool -pool_id 5 -pool_name QA_POOL_5 -capacity 2000G")["exit_code"] == 0
    pools = c.get("/api/v1/trainee/storage").json()["pools"]
    p5 = next(p for p in pools if p["pool_id"] == 5)
    assert p5["pool_name"] == "QA_POOL_5" and p5["status"] == "NORMAL" and p5["usage_rate"] == 0

    # Scenario 02 — Inspect RAID and Parity Group + fault propagation
    pgs = c.get("/api/v1/trainee/storage").json()["parity_groups"]
    assert pgs[0]["parity_group_id"] == "1-1" and pgs[0]["raid_level"] == "RAID6" and pgs[0]["drive_count"] == 8
    f_pg = faults.inject_fault(FaultType.DRIVE_FAILURE, "DRV-00-01")
    assert c.get("/api/v1/trainee/storage").json()["parity_groups"][0]["status"] == "DEGRADED"
    faults.recover_fault(f_pg.fault_id)
    assert c.get("/api/v1/trainee/storage").json()["parity_groups"][0]["status"] == "NORMAL"

    # Scenario 03 — Provision LDEV in Pool 5
    assert _cci(c, "raidcom add ldev -ldev_id 0x0100 -pool_id 5 -capacity 100G -ldev_name APP_DB_VOL")["exit_code"] == 0
    l100 = next(l for l in c.get("/api/v1/trainee/storage").json()["ldevs"] if l["ldev_id"] == 0x100)
    assert l100["pool_id"] == 5 and l100["capacity_bytes"] == 100 * 1024**3

    # Scenario 04 — Expand LDEV
    assert _cci(c, "raidcom extend ldev -ldev_id 0x0100 -capacity 50G")["exit_code"] == 0
    l100_ext = next(l for l in c.get("/api/v1/trainee/storage").json()["ldevs"] if l["ldev_id"] == 0x100)
    assert l100_ext["capacity_bytes"] == 150 * 1024**3
    p5_after = next(p for p in c.get("/api/v1/trainee/storage").json()["pools"] if p["pool_id"] == 5)
    assert p5_after["used_capacity_bytes"] == 150 * 1024**3

    # Scenario 05 — Delete LDEV safely (unused succeeds, mapped/replicated rejected)
    assert _cci(c, "raidcom add ldev -ldev_id 0x0101 -pool_id 5 -capacity 10G")["exit_code"] == 0
    assert _cci(c, "raidcom delete ldev -ldev_id 0x0101")["exit_code"] == 0
    assert _cci(c, "raidcom delete ldev -ldev_id 0x0000")["exit_code"] != 0  # mapped + SI
    assert _cci(c, "raidcom delete ldev -ldev_id 0x0008")["exit_code"] != 0  # TC

    # Scenario 06 — Configure FC Host Connectivity
    assert c.post("/api/v1/trainee/hosts/register-initiator", json={
        "port_id": "CL1-A", "host_group_id": 2, "initiator_wwn": "100000109B00FF01"
    }).json()["success"]

    # Scenario 07 — Map LDEV to Host
    assert c.post("/api/v1/trainee/hosts/map-lun", json={
        "port_id": "CL1-A", "host_group_id": 2, "lun_id": 0, "ldev_id": 0x100
    }).json()["success"]
    hgs = c.get("/api/v1/trainee/hosts").json()
    hg2 = next(h for h in hgs if h["port_id"] == "CL1-A" and h["host_group_id"] == 2)
    assert any(m["lun_id"] == 0 and m["ldev_id"] == 0x100 for m in hg2["lun_mappings"])

    # Scenario 08 — Multipath Failure (HOST_01 uses CL1-A & CL1-B)
    hs_before = next(h for h in c.get("/api/v1/trainee/host-simulator").json()["hosts"] if h["host_id"] == "HOST_01")
    assert hs_before["multipath_status"] == "ACTIVE_OPTIMIZED"
    c.post("/api/v1/trainee/ports/toggle-state", json={"port_id": "CL1-A"})
    hs_deg = next(h for h in c.get("/api/v1/trainee/host-simulator").json()["hosts"] if h["host_id"] == "HOST_01")
    assert hs_deg["multipath_status"] == "DEGRADED"
    c.post("/api/v1/trainee/ports/toggle-state", json={"port_id": "CL1-A"})

    # Scenario 09 — Brocade Fabric Troubleshooting
    assert "10:00:00:10:9b:00:ff:01" in _cci(c, "zoneshow")["stdout"]
    assert "0 Bad Ports" in _cci(c, "mapsdb")["stdout"]

    # Scenario 10 — LUN Unmapping
    assert c.post("/api/v1/trainee/hosts/unmap-lun", json={
        "port_id": "CL1-A", "host_group_id": 2, "lun_id": 0
    }).json()["success"]
    assert next(l for l in c.get("/api/v1/trainee/storage").json()["ldevs"] if l["ldev_id"] == 0x100)["num_ports"] == 0

    # Scenario 11 — ShadowImage Pair Workflow
    assert _cci(c, "raidcom add ldev -ldev_id 0x0110 -pool_id 5 -capacity 10G")["exit_code"] == 0
    assert _cci(c, "raidcom add ldev -ldev_id 0x0111 -pool_id 5 -capacity 10G")["exit_code"] == 0
    assert c.post("/v1/objects/storages/900001/local-copypairs", json={
        "pvolLdevId": 0x110, "svolLdevId": 0x111, "muNumber": 0
    }).status_code == 202
    c.post("/sim/v1/clock/advance", json={"seconds": 400})
    assert c.get("/v1/objects/storages/900001/local-copypairs/0110:0111:MU0").json()["status"] == "PAIR"
    assert c.post("/v1/objects/storages/900001/local-copypairs/0110:0111:MU0/actions/split/invoke").status_code == 202
    c.post("/sim/v1/clock/advance", json={"seconds": 20})
    assert c.get("/v1/objects/storages/900001/local-copypairs/0110:0111:MU0").json()["status"] == "PSUS"
    assert c.post("/v1/objects/storages/900001/local-copypairs/0110:0111:MU0/actions/resync/invoke").status_code == 202
    c.post("/sim/v1/clock/advance", json={"seconds": 400})
    assert c.get("/v1/objects/storages/900001/local-copypairs/0110:0111:MU0").json()["status"] == "PAIR"

    # Scenario 12 — TrueCopy Remote Path Failure & Recovery
    f_tc1 = faults.inject_fault(FaultType.TC_REMOTE_PATH_FAILED, "1")
    f_tc2 = faults.inject_fault(FaultType.TC_REMOTE_PATH_FAILED, "2")
    assert any(p.pair_status == TcPairStatus.PSUE for p in state.replication.truecopy_pairs.values())
    faults.recover_fault(f_tc1.fault_id)
    faults.recover_fault(f_tc2.fault_id)
    assert all(p.status == RemotePathStatus.NORMAL for p in state.replication.remote_systems[900002].path_groups[0].paths.values())

    # Scenario 13 — Universal Replicator Journal Full Fault
    f_ur = faults.inject_fault(FaultType.UR_JOURNAL_FULL, "0")
    assert state.replication.ur_journals[0].status == UrJournalStatus.HALTED
    assert state.replication.ur_journals[0].usage_percentage == 100
    assert c.get("/v1/objects/storages/900001/journals/0").json()["utilizationRate"] == 100
    assert "100%" in _cci(c, "raidcom get journal")["stdout"]
    assert any(p.pair_status == UrPairStatus.PFUS for p in state.replication.ur_pairs.values())
    faults.recover_fault(f_ur.fault_id)
    assert state.replication.ur_journals[0].status == UrJournalStatus.NORMAL
    assert c.get("/v1/objects/storages/900001/journals/0").json()["utilizationRate"] == 0

    # Scenario 14 — GAD Quorum Failure & Recovery
    f_gad = faults.inject_fault(FaultType.GAD_QUORUM_COMM_LOST, "0")
    assert state.replication.gad_quorums[0].status == QuorumDiskStatus.COMM_LOST
    assert any(p.io_mode in (GadIoMode.LOCAL, GadIoMode.BLOCK) for p in state.replication.gad_pairs.values())
    faults.recover_fault(f_gad.fault_id)
    assert state.replication.gad_quorums[0].status == QuorumDiskStatus.NORMAL

    # Scenario 15 — Drive Replacement (Fault -> FRU Remove -> Insert)
    f_drv = faults.inject_fault(FaultType.DRIVE_FAILURE, "DRV-00-02")
    assert c.get("/api/v1/trainee/storage").json()["parity_groups"][0]["status"] == "DEGRADED"
    assert c.post("/api/v1/trainee/hardware/fru", json={"component_id": "DRV-00-02", "action": "REMOVE"}).json()["status"] == "UNINSTALLED"
    assert c.post("/api/v1/trainee/hardware/fru", json={"component_id": "DRV-00-02", "action": "INSERT"}).json()["status"] == "NORMAL"
    faults.recover_fault(f_drv.fault_id)
    assert c.get("/api/v1/trainee/storage").json()["parity_groups"][0]["status"] == "NORMAL"

    # Scenario 16 — Controller Fault & Recovery
    f_ctl = faults.inject_fault(FaultType.CONTROLLER_FAILURE, "NODE-1")
    assert c.get("/api/v1/trainee/monitoring").json()["hardware"]["status"] == "CRITICAL"
    faults.recover_fault(f_ctl.fault_id)
    assert c.get("/api/v1/trainee/monitoring").json()["hardware"]["status"] == "NORMAL"

    # Scenario 17 — Snapshot and Atomic Restore
    snap = c.post("/sim/v1/snapshots", json={"snapshotId": "SCN17-SNAP", "description": "scn17"}).json()
    base_hash = SnapshotEngine.compute_state_hash(state)
    assert _cci(c, "raidcom add ldev -ldev_id 0x0199 -pool_id 5 -capacity 10G")["exit_code"] == 0
    assert SnapshotEngine.compute_state_hash(state) != base_hash
    assert c.post("/sim/v1/snapshots/restore", json={"snapshotData": snap}).status_code == 200
    assert SnapshotEngine.compute_state_hash(state) == base_hash

    # Scenario 18 — CCI and GUI Consistency
    assert _cci(c, "raidcom add ldev -ldev_id 0x0180 -pool_id 5 -capacity 20G -ldev_name GUI_CHECK")["exit_code"] == 0
    assert any(l["ldev_id"] == 0x180 and l["ldev_name"] == "GUI_CHECK" for l in c.get("/api/v1/trainee/storage").json()["ldevs"])
    assert "0180" in _cci(c, "raidcom get ldev")["stdout"]

    # Scenario 19 — Audit and Operation History
    audit = c.get("/api/v1/trainee/audit").json()
    assert len(audit) >= 10
    assert any("MAP_LUN" in str(a.get("action", "")) for a in audit)

    # Scenario 20 — Full Storage Engineer Practical Summary
    assert c.get("/api/v1/trainee/overview").json()["ldev_count"] >= 20
    assert c.get("/api/v1/trainee/hardware").json()["chassis_count"] == 1
    assert c.get("/api/v1/trainee/monitoring").json()["hardware"]["status"] == "NORMAL"


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 7 — SNAPSHOT, RESTORE & DETERMINISTIC REPLAY
# ═══════════════════════════════════════════════════════════════════════════

def test_phase7_snapshot_rejection_and_deterministic_replay():
    # Corrupt & invalid schema snapshot rejection must leave live state untouched
    state = CanonicalStateTree.create_default()
    snap = SnapshotEngine.create_snapshot(state, current_time=10.0, snapshot_id="S-BASE")
    orig_hash = SnapshotEngine.compute_state_hash(state)

    bad_schema = copy.deepcopy(snap)
    bad_schema["schema_version"] = "0.0.1"
    with pytest.raises(Exception):
        SnapshotEngine.atomic_restore(bad_schema, state)
    assert SnapshotEngine.compute_state_hash(state) == orig_hash

    corrupt = copy.deepcopy(snap)
    corrupt["state_tree"]["system"]["serial_number"] = 123456
    with pytest.raises(Exception):
        SnapshotEngine.atomic_restore(corrupt, state)
    assert SnapshotEngine.compute_state_hash(state) == orig_hash

    # Replay determinism: running identical sequence twice yields identical hash
    records = [
        ReplayRecord(record_id="R1", simulation_time=10, interface_type="CLOCK", operation="advance", parameters={"advance_seconds": 15}),
        ReplayRecord(record_id="R2", simulation_time=25, interface_type="FAULT", operation="inject", parameters={"fault_type": "DRIVE_FAILURE", "target_id": "DRV-00-00"}),
        ReplayRecord(record_id="R3", simulation_time=40, interface_type="CLOCK", operation="advance", parameters={"advance_seconds": 10}),
    ]
    hashes = []
    for _ in range(2):
        s_run = CanonicalStateTree.create_default()
        clk = SimulationClock(start_time=0.0)
        tx = TransactionEngine(s_run, clk, LockManager())
        fe = FaultEngine(tx)
        rep = ReplayEngine(clk)
        res = rep.replay_sequence(s_run, records, fault_engine=fe)
        assert res["error_count"] == 0 and res["success_count"] == 3
        hashes.append(res["final_state_hash"])
    assert hashes[0] == hashes[1]


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 10 & 11 — AUTH, SESSIONS & NEGATIVE TESTS
# ═══════════════════════════════════════════════════════════════════════════

def test_phase10_auth_limits_and_expiration(env):
    auth: AuthService = env["auth"]
    # Invalid login rejected
    with pytest.raises(Exception):
        auth.create_rest_session("admin", "wrong_pw", 0.0)
    # 64-session limit enforced
    tokens = []
    for i in range(64):
        s = auth.create_rest_session("admin", "raid", float(i))
        tokens.append(s.token)
    assert auth.get_active_session_count("REST") == 64
    with pytest.raises(Exception):
        auth.create_rest_session("admin", "raid", 65.0)
    # Logout frees a slot
    auth.invalidate_session(tokens[0])
    assert auth.get_active_session_count("REST") == 63
    # Expiration cleans stale sessions after timeout (1800s)
    expired = auth.cleanup_expired_sessions(5000.0)
    assert expired == 63
    assert auth.get_active_session_count("REST") == 0


def test_phase11_negative_testing_matrix(env):
    c = env["client"]
    # Invalid CCI syntax / unknown command
    assert _cci(c, "nonexistent_cmd --foo")["exit_code"] != 0
    # Zero / negative capacity LDEV & pool
    assert _cci(c, "raidcom add ldev -ldev_id 0x0200 -pool_id 0 -capacity 0G")["exit_code"] != 0
    assert _cci(c, "raidcom add ldev -ldev_id 0x0201 -pool_id 0 -capacity -5G")["exit_code"] != 0
    assert _cci(c, "raidcom add dp_pool -pool_id 99 -capacity -100G")["exit_code"] != 0
    # Missing pool
    assert _cci(c, "raidcom add ldev -ldev_id 0x0202 -pool_id 77 -capacity 10G")["exit_code"] != 0
    # Duplicate LUN / negative LUN / unknown port / empty WWPN
    assert not c.post("/api/v1/trainee/hosts/map-lun", json={"port_id": "CL1-A", "host_group_id": 0, "lun_id": 0, "ldev_id": 11}).json()["success"]
    assert not c.post("/api/v1/trainee/hosts/map-lun", json={"port_id": "CL1-A", "host_group_id": 0, "lun_id": -2, "ldev_id": 11}).json()["success"]
    assert not c.post("/api/v1/trainee/hosts/register-initiator", json={"port_id": "BAD", "host_group_id": 0, "initiator_wwn": "100000109B000088"}).json()["success"]
    assert not c.post("/api/v1/trainee/hosts/register-initiator", json={"port_id": "CL1-A", "host_group_id": 0, "initiator_wwn": ""}).json()["success"]
    # Invalid replication pair (same P-VOL and S-VOL)
    assert c.post("/v1/objects/storages/900001/local-copypairs", json={"pvolLdevId": 10, "svolLdevId": 10, "muNumber": 0}).status_code >= 400
    # Invalid remote pair type
    assert c.post("/v1/objects/storages/900001/remote-mirror-copypairs", json={
        "copyType": "INVALID", "pvolLdevId": 10, "remoteStorageDeviceId": "900002", "svolLdevId": 10
    }).status_code >= 400
    # Malformed workload profile
    assert c.post("/api/v1/trainee/performance/workload", json={"profile": "ULTRA_FAKE"}).status_code == 400
    # Invalid snapshot restore via API returns 4xx without altering state
    before_cnt = len(c.get("/api/v1/trainee/storage").json()["ldevs"])
    assert c.post("/sim/v1/snapshots/restore", json={"snapshotData": {"schema_version": "bad"}}).status_code >= 400
    assert len(c.get("/api/v1/trainee/storage").json()["ldevs"]) == before_cnt


# ═══════════════════════════════════════════════════════════════════════════
# PHASE 12 — MEASURED PERFORMANCE & STRESS BENCHMARKS
# ═══════════════════════════════════════════════════════════════════════════

def test_phase12_scaling_and_concurrency_benchmarks():
    tracemalloc.start()
    clk = SimulationClock()
    state = CanonicalStateTree.create_default()
    txn = TransactionEngine(state=state, lock_manager=LockManager(), clock=clk)
    bus = SimulatorEventBus()
    faults = FaultEngine(txn, registry=FaultRegistry(), event_bus=bus)
    mon = MonitoringEngine(state, fault_engine=faults)
    perf = PerformanceSimulationEngine(state)
    app = create_app(txn_engine=txn, fault_engine=faults, monitoring_engine=mon, event_bus=bus)
    app.include_router(create_trainee_router(txn_engine=txn, event_bus=bus, monitoring_engine=mon, performance_engine=perf))
    c = TestClient(app)

    # Create 1000 LDEVs directly through TransactionEngine in waves (100, 500, 1000)
    results = {}
    t0 = time.perf_counter()
    for i in range(16, 1016):
        txn.execute_create_ldev(ldev_id=i, size_bytes=10 * 1024**3, pool_id=0, name=f"STRESS_{i:04d}")
        if i in (99, 499, 999):
            t_read = time.perf_counter()
            r = c.get("/api/v1/trainee/storage")
            assert r.status_code == 200
            read_ms = (time.perf_counter() - t_read) * 1000.0
            t_snap = time.perf_counter()
            snap = SnapshotEngine.create_snapshot(state, current_time=clk.current_time)
            snap_ms = (time.perf_counter() - t_snap) * 1000.0
            results[i + 1] = {"read_ms": round(read_ms, 2), "snap_ms": round(snap_ms, 2), "ldevs": len(r.json()["ldevs"])}
    total_create_s = time.perf_counter() - t0
    assert len(state.storage.ldevs) == 1016

    # Concurrent read/write API burst (20 workers)
    t_conc = time.perf_counter()
    def _burst(idx: int) -> int:
        if idx % 2 == 0:
            return c.get("/api/v1/trainee/storage").status_code
        return c.get("/api/v1/trainee/performance").status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        codes = list(ex.map(_burst, range(40)))
    conc_ms = (time.perf_counter() - t_conc) * 1000.0
    assert all(code == 200 for code in codes)

    _, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(
        f"\n[STRESS_BENCH] 1000_ldev_create_s={total_create_s:.3f} "
        f"stages={results} concurrent_40req_ms={conc_ms:.2f} "
        f"peak_mem_mb={peak_mem / (1024 * 1024):.2f}"
    )
    assert peak_mem < 512 * 1024 * 1024
