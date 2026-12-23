"""Pytest fixtures for Phase 2 test suite."""

import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.cci.parser import CciAdapter
from vsp5600.adapters.rest.app import create_app
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine


@pytest.fixture
def phase2_env():
    """Builds a fresh authoritative simulator backend environment for Phase 2 testing."""
    state = CanonicalStateTree.create_default()
    clock = SimulationClock(start_time=1700000000.0)
    lock_mgr = ResourceLockManager()
    txn_engine = TransactionEngine(state=state, clock=clock, lock_manager=lock_mgr)
    cci_adapter = CciAdapter(txn_engine=txn_engine)
    rest_app = create_app(txn_engine=txn_engine)
    client = TestClient(rest_app)

    # Standard HORCM mapping for test group "ORA_GRP"
    horcm_mapping = {
        "ORA_GRP:pvol_dev": (0x0001, 0x0002),
        "ORA_GRP:pvol_dev_mu1": (0x0001, 0x0003),
        "ORA_GRP:pvol_dev_mu2": (0x0001, 0x0004),
        "ORA_GRP:pvol_dev_mu3": (0x0001, 0x0005),
    }

    return {
        "state": state,
        "clock": clock,
        "lock_mgr": lock_mgr,
        "txn_engine": txn_engine,
        "cci": cci_adapter,
        "rest_client": client,
        "mapping": horcm_mapping
    }
