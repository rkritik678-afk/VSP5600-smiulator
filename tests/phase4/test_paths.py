"""Tests for Logical Path creation, state mutation, and fault propagation.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-130).
"""

import pytest

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.models import PathState, PortState
from vsp5600.domain.host.models import LogicalPath


def test_logical_path_creation_and_state_transition(phase4_env):
    """Verifies creating and transitioning logical path states via TransactionEngine."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    path_id = "PATH_HOST01_CL1A"
    path = txn_engine.execute_set_path_state(
        path_id=path_id,
        state=PathState.AVAILABLE,
    )
    assert path.path_id == path_id
    assert path.state == PathState.AVAILABLE
    assert path_id in state.host.paths

    # Administratively block path
    path_blocked = txn_engine.execute_set_path_state(
        path_id=path_id,
        state=PathState.BLOCKED,
        failure_reason="Cable maintenance",
    )
    assert path_blocked.state == PathState.BLOCKED
    assert path_blocked.failure_reason == "Cable maintenance"
    assert state.host.paths[path_id].state == PathState.BLOCKED


def test_logical_path_failure_injection(phase4_env):
    """Verifies simulating link fault on logical path."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    path_id = "PATH_HOST01_CL2B"
    path_failed = txn_engine.execute_set_path_state(
        path_id=path_id,
        state=PathState.FAILED,
        failure_reason="SFP optical link loss",
    )
    assert path_failed.state == PathState.FAILED
    assert path_failed.failure_reason == "SFP optical link loss"
