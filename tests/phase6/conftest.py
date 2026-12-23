"""Pytest configuration and shared fixtures for Phase 6 interface tests."""

import pytest
from fastapi.testclient import TestClient

from vsp5600.adapters.cci.parser import CciAdapter
from vsp5600.adapters.rest.app import create_app
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.services.job_service import JobService


@pytest.fixture
def state():
    return CanonicalStateTree.create_default()


@pytest.fixture
def clock():
    return SimulationClock(start_time=0.0)


@pytest.fixture
def lock_manager():
    return ResourceLockManager()


@pytest.fixture
def txn_engine(state, clock, lock_manager):
    engine = TransactionEngine(state, clock, lock_manager)
    # Register default remote partner system (900002) and path group 0 if needed
    if 900002 not in engine.state.replication.remote_systems:
        engine.execute_add_remote_system(serial_number=900002, model="VSP 5600")
    rs = engine.state.replication.remote_systems[900002]
    if 0 not in rs.path_groups:
        engine.execute_add_remote_path_group(
            remote_serial=900002,
            path_group_id=0,
            min_paths=1,
            rio_mih_seconds=15,
            blocked_path_monitoring_seconds=40
        )
        engine.execute_add_remote_path(
            remote_serial=900002,
            path_group_id=0,
            local_port_id="CL1-A",
            remote_port_id="CL1-A",
            rtt_ms=1
        )
    return engine


@pytest.fixture
def auth_service():
    return AuthService()


@pytest.fixture
def job_service():
    return JobService()


@pytest.fixture
def cci_adapter(txn_engine, auth_service):
    return CciAdapter(txn_engine, auth_service)


@pytest.fixture
def rest_client(txn_engine, auth_service, job_service):
    app = create_app(txn_engine, auth_service, job_service)
    return TestClient(app)
