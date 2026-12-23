"""Tests for all 5 Replication Products through Production CCI and REST Interfaces."""

import pytest


def test_shadowimage_interface_lifecycle(cci_adapter, rest_client, clock):
    # REST Create
    res = rest_client.post(
        "/v1/objects/storages/900001/local-copypairs",
        json={"pvolLdevId": 1, "svolLdevId": 2, "muNumber": 0, "copyPace": 3}
    )
    assert res.status_code == 202
    clock.advance(400.0)

    # CCI Split
    mapping = {"SI_GRP:SI_DEV": (0x0001, 0x0002)}
    code, out, err = cci_adapter.execute_command("pairsplit -g SI_GRP -d SI_DEV -m 0", mapping)
    assert code == 0

    # REST Read
    res = rest_client.get("/v1/objects/storages/900001/local-copypairs/1:0")
    assert res.status_code == 200
    assert res.json()["status"] == "PSUS"


def test_thinimage_interface_lifecycle(rest_client, clock):
    # REST Create snapshot
    res = rest_client.post(
        "/v1/objects/storages/900001/snapshots",
        json={"pvolLdevId": 3, "svolLdevId": 4, "poolId": 0, "snapshotId": 10}
    )
    assert res.status_code == 202

    # REST Split snapshot
    res_split = rest_client.post("/v1/objects/storages/900001/snapshots/10/actions/split/invoke")
    assert res_split.status_code == 202

    # REST Detail query
    res_get = rest_client.get("/v1/objects/storages/900001/snapshots/10")
    assert res_get.status_code == 200
    assert res_get.json()["status"] == "PSUS"


def test_truecopy_interface_lifecycle(rest_client, clock):
    # REST Create TC pair
    res = rest_client.post(
        "/v1/objects/storages/900001/remote-mirror-copypairs",
        json={
            "copyType": "TC",
            "pvolLdevId": 5,
            "remoteStorageDeviceId": "900002",
            "svolLdevId": 6,
            "fenceLevel": "data"
        }
    )
    assert res.status_code == 202

    # REST Split TC pair
    res_split = rest_client.post(
        "/v1/objects/storages/900001/remote-mirror-copypairs/5:900002:6/actions/split/invoke",
        json={"secondaryVolumeWrite": True}
    )
    assert res_split.status_code == 202

    # REST Query detail
    res_get = rest_client.get("/v1/objects/storages/900001/remote-mirror-copypairs/5:900002:6")
    assert res_get.status_code == 200
    assert res_get.json()["status"] == "PSUS"


def test_universal_replicator_interface_lifecycle(rest_client, clock):
    # Create UR Journal
    res_j = rest_client.post(
        "/v1/objects/storages/900001/journals",
        json={"journalId": 10, "inflowControl": False, "dataOverflowWatch": 60, "journalVolumeLdevIds": [7]}
    )
    assert res_j.status_code == 202

    # Create UR Pair
    res_p = rest_client.post(
        "/v1/objects/storages/900001/remote-mirror-copypairs",
        json={
            "copyType": "UR",
            "pvolLdevId": 8,
            "remoteStorageDeviceId": "900002",
            "svolLdevId": 9,
            "journalId": 10
        }
    )
    assert res_p.status_code == 202

    # Query UR Pair
    res_get = rest_client.get("/v1/objects/storages/900001/remote-mirror-copypairs/8:10:9")
    assert res_get.status_code == 200
    assert res_get.json()["copyType"] == "UR"


def test_gad_interface_lifecycle(rest_client, clock):
    # Create Quorum
    res_q = rest_client.post(
        "/v1/objects/storages/900001/quorums",
        json={"quorumId": 2, "timeoutSeconds": 20}
    )
    assert res_q.status_code == 202

    # Create GAD Pair
    res_p = rest_client.post(
        "/v1/objects/storages/900001/remote-mirror-copypairs",
        json={
            "copyType": "GAD",
            "pvolLdevId": 10,
            "remoteStorageDeviceId": "900002",
            "svolLdevId": 11,
            "quorumId": 2
        }
    )
    assert res_p.status_code == 202

    # Query GAD Pair
    res_get = rest_client.get("/v1/objects/storages/900001/remote-mirror-copypairs/10:900002:11")
    assert res_get.status_code == 200
    assert res_get.json()["copyType"] == "GAD"
    assert res_get.json()["ioMode"] == "Mirror (RL)"
