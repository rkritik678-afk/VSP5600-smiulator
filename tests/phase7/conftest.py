"""Pytest Fixtures for Phase 7: Faults, Monitoring, Events, Replay, Scenarios & Training Engine."""

import pytest
from starlette.testclient import TestClient

from vsp5600.adapters.rest.app import create_app
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import LockManager
from vsp5600.core.replay import ReplayEngine
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.registry import FaultRegistry
from vsp5600.domain.monitoring.engine import MonitoringEngine
from vsp5600.domain.scenarios.engine import ScenarioEngine
from vsp5600.domain.scenarios.registry import ScenarioRegistry
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.services.job_service import JobService
from vsp5600.domain.services.replication_service import ReplicationService
from vsp5600.domain.training.engine import TrainingEngine


@pytest.fixture
def sim_clock():
    return SimulationClock()


@pytest.fixture
def state_tree():
    return CanonicalStateTree.create_default()


@pytest.fixture
def txn_engine(state_tree, sim_clock):
    return TransactionEngine(
        state=state_tree,
        lock_manager=LockManager(),
        clock=sim_clock,
    )


@pytest.fixture
def event_bus():
    return SimulatorEventBus()


@pytest.fixture
def fault_registry():
    return FaultRegistry()


@pytest.fixture
def fault_engine(txn_engine, fault_registry):
    return FaultEngine(txn_engine, registry=fault_registry)


@pytest.fixture
def monitoring_engine(txn_engine):
    return MonitoringEngine(txn_engine.state)


@pytest.fixture
def replay_engine(sim_clock):
    return ReplayEngine(sim_clock)


@pytest.fixture
def scenario_registry():
    return ScenarioRegistry()


@pytest.fixture
def scenario_engine(scenario_registry, event_bus):
    return ScenarioEngine(registry=scenario_registry, event_bus=event_bus)


@pytest.fixture
def training_engine(scenario_engine, fault_engine, sim_clock):
    return TrainingEngine(scenario_engine, fault_engine, sim_clock)


@pytest.fixture
def rest_client(txn_engine, fault_engine, monitoring_engine, replay_engine, scenario_engine, training_engine):
    app = create_app(
        txn_engine=txn_engine,
        fault_engine=fault_engine,
        monitoring_engine=monitoring_engine,
        replay_engine=replay_engine,
        scenario_engine=scenario_engine,
        training_engine=training_engine,
    )
    return TestClient(app)
