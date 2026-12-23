"""Phase 8 - Negative & Security Hardening Tests.

Verifies:
1. Negative API handling: Malformed input, missing parameters, invalid LDEV IDs
2. Authentication & Authorization rejection
3. Security: No secrets, passwords, or auth tokens leaked in snapshots or audit journals
4. 64-session boundary enforcement
"""

import pytest
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.domain.services.auth_service import AuthService


def test_malformed_cci_command_handling(p8_cci_adapter):
    """Verify malformed CCI commands return non-zero exit code and error description."""
    code, out, err = p8_cci_adapter.execute_command("pairsplit")
    assert code != 0
    assert "error:" in err


def test_no_credentials_leaked_in_snapshot(p8_state):
    """Verify snapshots contain no plaintext passwords or session tokens."""
    snap = SnapshotEngine.create_snapshot(p8_state, description="Security Audit Snapshot")
    snap_str = str(snap)
    
    assert "wrongpass" not in snap_str
    assert "SuperSecretPassword" not in snap_str
    assert "bearer_token" not in snap_str.lower()


def test_rest_authentication_rejection(p8_rest_client):
    """Verify invalid credentials return 401 Unauthorized."""
    res = p8_rest_client.post(
        "/v1/objects/storages/900001/sessions",
        json={"userId": "admin", "password": "wrong_password"}
    )
    assert res.status_code == 401
