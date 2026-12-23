"""Tests for Authentication, Authorization, and Session Management across CCI and REST."""

import pytest
from vsp5600.core.errors import AuthenticationError, PreconditionError


def test_cci_authentication_lifecycle(cci_adapter):
    # Valid login
    code, out, err = cci_adapter.execute_command("raidcom -login admin raid")
    assert code == 0
    assert "Login successful" in out
    assert cci_adapter.active_session_token is not None

    # Logout
    code, out, err = cci_adapter.execute_command("raidcom -logout")
    assert code == 0
    assert "Logout successful" in out
    assert cci_adapter.active_session_token is None

    # Invalid login
    code, out, err = cci_adapter.execute_command("raidcom -login admin wrongpass")
    assert code != 0
    assert "Authentication failed" in err


def test_rest_authentication_lifecycle(rest_client):
    # Valid login
    res = rest_client.post(
        "/v1/objects/storages/900001/sessions",
        json={"userId": "admin", "password": "raid"}
    )
    assert res.status_code == 200
    data = res.json()
    assert "token" in data
    assert "sessionId" in data
    token = data["token"]

    # Discard session
    del_res = rest_client.delete(
        f"/v1/objects/storages/900001/sessions/{data['sessionId']}",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert del_res.status_code == 204


def test_rest_64_session_limit_enforcement(auth_service):
    """Enforces the documented maximum limit of 64 concurrent REST sessions."""
    tokens = []
    # Create 64 sessions successfully
    for i in range(64):
        s = auth_service.create_rest_session("admin", "raid", current_time=100.0)
        tokens.append(s.token)

    assert auth_service.get_active_session_count("REST") == 64

    # 65th session must be rejected with PreconditionError
    with pytest.raises(PreconditionError) as exc_info:
        auth_service.create_rest_session("admin", "raid", current_time=100.0)
    assert "Maximum concurrent REST session limit (64) reached" in str(exc_info.value)

    # Invalidate one session and verify a new one can now be created
    auth_service.invalidate_session(tokens[0])
    assert auth_service.get_active_session_count("REST") == 63

    s_new = auth_service.create_rest_session("admin", "raid", current_time=100.0)
    assert s_new is not None
    assert auth_service.get_active_session_count("REST") == 64
