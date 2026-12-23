"""Cross-interface and REST/CCI Convergence Tests under Injected Faults."""

import pytest

from vsp5600.domain.faults.models import FaultType
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.storage.models import ParityGroupStatus


def test_rest_simulator_control_fault_endpoints(rest_client):
    """Verify REST API /sim/v1/faults operations."""
    # Inject fault via REST
    inj_res = rest_client.post(
        "/sim/v1/faults",
        json={
            "faultType": "DRIVE_FAILURE",
            "targetType": "DRIVE",
            "targetId": "DRV-00-01",
            "severity": "CRITICAL",
        },
    )
    assert inj_res.status_code == 201
    data = inj_res.json()
    assert data["status"] == "ACTIVE"
    fid = data["faultId"]

    # List active faults
    list_res = rest_client.get("/sim/v1/faults?active_only=true")
    assert list_res.status_code == 200
    faults = list_res.json()
    assert any(f["fault_id"] == fid for f in faults)

    # Recover fault
    rec_res = rest_client.post(f"/sim/v1/faults/{fid}/recover", json={"recoveryType": "OPERATOR"})
    assert rec_res.status_code == 200
    assert rec_res.json()["recovered"]["state"] == "CLEARED"


def test_rest_monitoring_health_endpoint(rest_client, fault_engine):
    """Verify /sim/v1/monitoring/health reflects injected faults dynamically."""
    # Initially normal
    h1 = rest_client.get("/sim/v1/monitoring/health").json()
    assert h1["system_status"] == "NORMAL"

    # Inject Drive Fault
    fault_engine.inject_fault(
        fault_type=FaultType.DRIVE_FAILURE,
        target_id="DRV-00-02",
    )

    # Check health report again
    h2 = rest_client.get("/sim/v1/monitoring/health").json()
    assert h2["system_status"] == "CRITICAL"
    assert h2["hardware"]["status"] == "CRITICAL"


def test_rest_scenario_and_training_api_flow(rest_client):
    """Verify end-to-end training session flow via REST endpoints."""
    # 1. List scenarios
    scn_res = rest_client.get("/sim/v1/scenarios")
    assert scn_res.status_code == 200
    scenarios = scn_res.json()
    assert len(scenarios) >= 7

    # 2. Create training session
    ses_res = rest_client.post(
        "/sim/v1/training/sessions",
        json={"scenarioId": "SCN-HW-001", "traineeId": "student_bob"},
    )
    assert ses_res.status_code == 201
    session = ses_res.json()
    sid = session["session_id"]
    assert session["status"] == "RUNNING"

    # 3. Record trainee action
    act_res = rest_client.post(
        f"/sim/v1/training/sessions/{sid}/action",
        json={
            "interface": "REST",
            "operation": "get_parity_group",
            "details": {"pgId": "1-1"},
        },
    )
    assert act_res.status_code == 200
    assert act_res.json()["action_id"].startswith("ACT-")

    # 4. Evaluate score
    eval_res = rest_client.post(f"/sim/v1/training/sessions/{sid}/evaluate")
    assert eval_res.status_code == 200
    score = eval_res.json()
    assert "total_score" in score
    assert "explanation" in score


def test_rest_snapshot_create_and_restore_api(rest_client):
    """Verify REST API /sim/v1/snapshots creation and atomic restore."""
    # Create snapshot
    snap_res = rest_client.post(
        "/sim/v1/snapshots",
        json={"description": "REST API Test Snapshot"},
    )
    assert snap_res.status_code == 201
    snap = snap_res.json()
    assert snap["schema_version"] == "1.2.0"
    assert "checksum_sha256" in snap

    # Restore snapshot
    restore_res = rest_client.post(
        "/sim/v1/snapshots/restore",
        json={"snapshotData": snap},
    )
    assert restore_res.status_code == 200
    assert restore_res.json()["status"] == "RESTORED"
