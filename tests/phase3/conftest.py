"""Pytest fixtures for Phase 3 Core Storage & Hardware Engine test suite."""

import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.cci.parser import CciAdapter
from vsp5600.adapters.rest.app import create_app
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine


@pytest.fixture
def phase3_env():
    """Builds a fresh authoritative simulator backend environment for Phase 3 testing."""
    state = CanonicalStateTree.create_default()
    clock = SimulationClock(start_time=1700000000.0)
    lock_mgr = ResourceLockManager()
    txn_engine = TransactionEngine(state=state, clock=clock, lock_manager=lock_mgr)
    cci_adapter = CciAdapter(txn_engine=txn_engine)
    rest_app = create_app(txn_engine=txn_engine)
    client = TestClient(rest_app)

    return {
        "state": state,
        "clock": clock,
        "lock_mgr": lock_mgr,
        "txn_engine": txn_engine,
        "cci": cci_adapter,
        "rest_client": client,
    }
