"""Tests for CCI and REST Canonical State Convergence.

Verifies that operations performed through CCI and REST converge onto the exact same
authoritative CanonicalStateTree without private state duplication.
"""

import pytest


def test_create_via_cci_read_via_rest(cci_adapter, rest_client, txn_engine, clock):
    # 1. Create SI pair through CCI
    mapping = {"GRP01:DEV01": (0x0001, 0x0002)}
    code, out, err = cci_adapter.execute_command("paircreate -g GRP01 -d DEV01 -m 0 -c 3", mapping)
    assert code == 0

    # 2. Advance clock to complete initial synchronization
    clock.advance(400.0)

    # 3. Read through REST API
    res = rest_client.get("/v1/objects/storages/900001/local-copypairs")
    assert res.status_code == 200
    pairs = res.json()
    found = [p for p in pairs if p["pvolLdevId"] == 1 and p["svolLdevId"] == 2]
    assert len(found) == 1
    p = found[0]
    assert p["pvolLdevId"] == 1
    assert p["svolLdevId"] == 2
    assert p["muNumber"] == 0
    assert p["status"] == "PAIR"
    assert p["syncRate"] == 100


def test_create_via_rest_read_via_cci(cci_adapter, rest_client, txn_engine, clock):
    # 1. Create GAD pair through REST
    # First create Quorum
    q_res = rest_client.post(
        "/v1/objects/storages/900001/quorums",
        json={"quorumId": 1, "timeoutSeconds": 15}
    )
    assert q_res.status_code == 202

    # Create GAD Pair
    pair_res = rest_client.post(
        "/v1/objects/storages/900001/remote-mirror-copypairs",
        json={
            "copyType": "GAD",
            "pvolLdevId": 3,
            "remoteStorageDeviceId": "900002",
            "svolLdevId": 4,
            "quorumId": 1
        }
    )
    assert pair_res.status_code == 202

    # Advance clock to complete initial synchronization
    clock.advance(400.0)

    # 2. Read through CCI pairdisplay
    mapping = {"GAD_GRP:DEV01": (0x0003, 0x0004)}
    code, out, err = cci_adapter.execute_command("pairdisplay -g GAD_GRP -fxce -CLI", mapping)
    assert code == 0
    assert "GAD_GRP" in out
    assert "PAIR" in out


def test_mutate_via_cci_verify_via_rest(cci_adapter, rest_client, txn_engine, clock):
    mapping = {"GRP02:DEV02": (0x0005, 0x0006)}
    cci_adapter.execute_command("paircreate -g GRP02 -d DEV02 -m 0", mapping)
    clock.advance(400.0)

    # Split via CCI
    code, out, err = cci_adapter.execute_command("pairsplit -g GRP02 -d DEV02 -m 0", mapping)
    assert code == 0

    # Verify status in REST
    res = rest_client.get("/v1/objects/storages/900001/local-copypairs/5:0")
    assert res.status_code == 200
    assert res.json()["status"] == "PSUS"


def test_mutate_via_rest_verify_via_cci(cci_adapter, rest_client, txn_engine, clock):
    mapping = {"GRP03:DEV03": (0x0007, 0x0008)}
    cci_adapter.execute_command("paircreate -g GRP03 -d DEV03 -m 0", mapping)
    clock.advance(400.0)
    cci_adapter.execute_command("pairsplit -g GRP03 -d DEV03 -m 0", mapping)

    # Resync via REST
    res = rest_client.post("/v1/objects/storages/900001/local-copypairs/7:0/actions/resync/invoke")
    assert res.status_code == 202

    # Verify via CCI pairdisplay
    code, out, err = cci_adapter.execute_command("pairdisplay -g GRP03 -fc", mapping)
    assert code == 0
    assert "COPY" in out or "PAIR" in out
