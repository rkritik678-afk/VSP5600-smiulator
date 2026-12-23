"""Negative test cases for production interfaces."""

import pytest


def test_rest_invalid_copy_type_rejection(rest_client):
    res = rest_client.post(
        "/v1/objects/storages/900001/remote-mirror-copypairs",
        json={
            "copyType": "INVALID_TYPE",
            "pvolLdevId": 1,
            "remoteStorageDeviceId": "900002",
            "svolLdevId": 2
        }
    )
    assert res.status_code == 400
    data = res.json()
    assert "errorSource" in data["detail"]
    assert "Unsupported copyType" in data["detail"]["message"]


def test_rest_nonexistent_resource_query_404(rest_client):
    res = rest_client.get("/v1/objects/storages/900001/local-copypairs/nonexistent_pair_id")
    assert res.status_code == 404
    data = res.json()
    assert "not found" in data["detail"]["message"]


def test_cci_syntax_error_rejection(cci_adapter):
    code, out, err = cci_adapter.execute_command("pairsplit")
    assert code != 0
    assert "error:" in err


def test_rest_invalid_snapshot_query_404(rest_client):
    res = rest_client.get("/v1/objects/storages/900001/snapshots/99999")
    assert res.status_code == 404
