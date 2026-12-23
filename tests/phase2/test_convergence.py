"""Dual-Interface Convergence & Cross-Protocol Invariant Tests.

Verifies bidirectional convergence between Command Control Interface (CCI) and
Configuration Manager REST API across all implemented ShadowImage operations:
- Direction 1: CCI Invocations -> Verified in REST API Endpoints
- Direction 2: REST API Operations -> Verified in CCI CLI Queries
"""

from vsp5600.domain.replication.shadowimage import SiPairStatus


def test_dual_interface_full_lifecycle_convergence(phase2_env):
    """Verifies bidirectional convergence across create, split, resync, and delete operations."""
    cci = phase2_env["cci"]
    rest = phase2_env["rest_client"]
    clock = phase2_env["clock"]
    mapping = phase2_env["mapping"]

    # =========================================================================
    # Step 1: CCI paircreate -> REST GET verification
    # =========================================================================
    rc, stdout, stderr = cci.execute_command("paircreate -g ORA_GRP -d pvol_dev -m 0 -c 15", mapping)
    assert rc == 0

    # Query via REST GET collection
    res = rest.get("/v1/objects/storages/900001/local-copypairs")
    assert res.status_code == 200
    pairs = res.json()
    assert len(pairs) == 1
    pair_id = pairs[0]["localCopyPairId"]
    assert pairs[0]["pvolLdevId"] == 1
    assert pairs[0]["svolLdevId"] == 2
    assert pairs[0]["status"] == "COPY"

    # Query via REST GET single object
    res_single = rest.get(f"/v1/objects/storages/900001/local-copypairs/{pair_id}")
    assert res_single.status_code == 200
    assert res_single.json()["status"] == "COPY"

    # Advance clock to reach PAIR
    clock.advance(100.0)
    res_pair = rest.get(f"/v1/objects/storages/900001/local-copypairs/{pair_id}")
    assert res_pair.json()["status"] == "PAIR"

    # =========================================================================
    # Step 2: REST split invoke -> CCI pairdisplay verification
    # =========================================================================
    res_split = rest.post(f"/v1/objects/storages/900001/local-copypairs/{pair_id}/actions/split/invoke")
    assert res_split.status_code == 202
    clock.advance(20.0)  # Complete steady split

    # Query via CCI pairdisplay
    rc, stdout, _ = cci.execute_command("pairdisplay -g ORA_GRP -d pvol_dev -fc", mapping)
    assert rc == 0
    assert "PSUS" in stdout

    # =========================================================================
    # Step 3: CCI pairresync -> REST GET verification
    # =========================================================================
    rc, _, _ = cci.execute_command("pairresync -g ORA_GRP -d pvol_dev -m 0", mapping)
    assert rc == 0

    # REST observes COPY(RS) initially, then PAIR after clock advance
    res_resync = rest.get(f"/v1/objects/storages/900001/local-copypairs/{pair_id}")
    assert res_resync.json()["status"] == "COPY(RS)"

    clock.advance(10.0)
    res_resynced = rest.get(f"/v1/objects/storages/900001/local-copypairs/{pair_id}")
    assert res_resynced.json()["status"] == "PAIR"

    # =========================================================================
    # Step 4: REST delete -> CCI pairdisplay verification
    # =========================================================================
    res_del = rest.delete(f"/v1/objects/storages/900001/local-copypairs/{pair_id}")
    assert res_del.status_code == 202

    # Query via CCI pairdisplay (should show no matching active pair)
    rc, stdout, _ = cci.execute_command("pairdisplay -g ORA_GRP -d pvol_dev -fc", mapping)
    assert "900001" not in stdout
    # Query via REST collection (should be empty list)
    res_empty = rest.get("/v1/objects/storages/900001/local-copypairs")
    assert len(res_empty.json()) == 0
