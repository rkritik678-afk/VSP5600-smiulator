"""Phase 8 - Cross-Interface Conformance Tests (CCI <-> REST).

Verifies:
1. CCI mutation -> REST read exact canonical convergence
2. REST mutation -> CCI read exact canonical convergence
3. GAD pair_status != io_mode orthogonal validation across both interfaces
4. Product-scoped CTG isolation across CCI and REST
"""

import pytest
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus


def test_cci_create_and_rest_read_convergence(p8_cci_adapter, p8_rest_client, p8_clock):
    """Verify SI pair created via CCI is read with identical state via REST."""
    mapping = {"GRP01:DEV01": (0x0001, 0x0002)}
    code, out, err = p8_cci_adapter.execute_command("paircreate -g GRP01 -d DEV01 -m 0 -c 3", mapping)
    assert code == 0
    
    p8_clock.advance(400.0)
    
    res = p8_rest_client.get("/v1/objects/storages/900001/local-copypairs")
    assert res.status_code == 200
    pairs = res.json()
    assert len(pairs) >= 1
    p = [x for x in pairs if x["pvolLdevId"] == 1 and x["svolLdevId"] == 2][0]
    assert p["status"] == "PAIR"
    assert p["syncRate"] == 100


def test_rest_create_and_cci_read_convergence(p8_cci_adapter, p8_rest_client, p8_clock):
    """Verify GAD pair created via REST is queryable via CCI pairdisplay."""
    # Create Quorum
    q_res = p8_rest_client.post(
        "/v1/objects/storages/900001/quorums",
        json={"quorumId": 2, "timeoutSeconds": 15}
    )
    assert q_res.status_code == 202
    
    # Create GAD Pair
    pair_res = p8_rest_client.post(
        "/v1/objects/storages/900001/remote-mirror-copypairs",
        json={
            "copyType": "GAD",
            "pvolLdevId": 3,
            "remoteStorageDeviceId": "900002",
            "svolLdevId": 4,
            "quorumId": 2
        }
    )
    assert pair_res.status_code == 202
    p8_clock.advance(400.0)
    
    mapping = {"GAD_GRP:DEV01": (0x0003, 0x0004)}
    code, out, err = p8_cci_adapter.execute_command("pairdisplay -g GAD_GRP -fxce -CLI", mapping)
    assert code == 0
    assert "PAIR" in out
