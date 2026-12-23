"""Tests for REST API Asynchronous Job Model and Simulation Clock integration."""

import pytest


def test_rest_async_job_creation_and_query(rest_client, clock, txn_engine):
    # Post local copy pair creation (returns HTTP 202 Accepted with Job ID)
    res = rest_client.post(
        "/v1/objects/storages/900001/local-copypairs",
        json={
            "pvolLdevId": 1,
            "svolLdevId": 2,
            "muNumber": 0,
            "copyPace": 3
        }
    )
    assert res.status_code == 202
    data = res.json()
    assert "jobId" in data
    job_id = data["jobId"]
    assert job_id == 1001

    # Query job status
    job_res = rest_client.get(f"/v1/objects/storages/900001/jobs/{job_id}")
    assert job_res.status_code == 200
    job_data = job_res.json()
    assert job_data["jobId"] == job_id
    assert job_data["status"] == "Completed"
    assert len(job_data["affectedResources"]) > 0


def test_simulation_clock_control_api(rest_client, txn_engine):
    # Advance clock via /sim/v1/clock/advance
    adv_res = rest_client.post(
        "/sim/v1/clock/advance",
        json={"seconds": 120.0}
    )
    assert adv_res.status_code == 200
    adv_data = adv_res.json()
    assert adv_data["current_time"] == 120.0

    # Query clock state
    clock_res = rest_client.get("/sim/v1/clock")
    assert clock_res.status_code == 200
    clock_data = clock_res.json()
    assert clock_data["current_time"] == 120.0
