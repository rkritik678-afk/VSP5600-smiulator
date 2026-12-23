"""Main ASGI entrypoint for Hitachi VSP 5600 Simulator Backend.

Starts the FastAPI server with authoritative engines, state trees, and CORS support.
"""

import os
from pathlib import Path
import sys

# Ensure local workspace src/ takes precedence over any global editable install
_LOCAL_SRC = str(Path(__file__).resolve().parent / "src")
if _LOCAL_SRC not in sys.path:
    sys.path.insert(0, _LOCAL_SRC)

from fastapi.middleware.cors import CORSMiddleware

from vsp5600.adapters.rest.app import create_app
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import LockManager
from vsp5600.core.replay import ReplayEngine
from vsp5600.core.state import CanonicalStateTree, seed_demo_topology
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.events.models import SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.registry import FaultRegistry
from vsp5600.domain.monitoring.engine import MonitoringEngine
from vsp5600.domain.monitoring.performance import PerformanceSimulationEngine
from vsp5600.domain.scenarios.engine import ScenarioEngine
from vsp5600.domain.scenarios.registry import ScenarioRegistry
from vsp5600.domain.services.auth_service import AuthService
from vsp5600.domain.services.job_service import JobService
from vsp5600.domain.training.engine import TrainingEngine

# 1. Core simulation primitives (pristine baseline + live demo topology)
sim_clock = SimulationClock()
state_tree = CanonicalStateTree.create_default()
seed_demo_topology(state_tree)
lock_mgr = LockManager()
txn_engine = TransactionEngine(
    state=state_tree,
    lock_manager=lock_mgr,
    clock=sim_clock,
)

# 2. Shared event bus & domain subsystems
event_bus = SimulatorEventBus()
fault_registry = FaultRegistry()
fault_engine = FaultEngine(txn_engine, registry=fault_registry, event_bus=event_bus)
monitoring_engine = MonitoringEngine(txn_engine.state, fault_engine=fault_engine, event_bus=event_bus)
performance_engine = PerformanceSimulationEngine(txn_engine.state)
replay_engine = ReplayEngine(sim_clock)
scenario_registry = ScenarioRegistry()
scenario_engine = ScenarioEngine(registry=scenario_registry, event_bus=event_bus)
training_engine = TrainingEngine(scenario_engine, fault_engine, sim_clock)
auth_service = AuthService()
job_service = JobService()

# 3. Create FastAPI app
app = create_app(
    txn_engine=txn_engine,
    auth_service=auth_service,
    job_service=job_service,
    fault_engine=fault_engine,
    monitoring_engine=monitoring_engine,
    replay_engine=replay_engine,
    scenario_engine=scenario_engine,
    training_engine=training_engine,
    event_bus=event_bus,
)

# 4. Mount Trainee UI read models & WebSocket handlers (/ws/events, /ws/cci, /api/v1/trainee/...)
from vsp5600.adapters.rest.trainee import create_trainee_router
trainee_router = create_trainee_router(
    txn_engine=txn_engine,
    event_bus=event_bus,
    monitoring_engine=monitoring_engine,
    performance_engine=performance_engine,
    auth_service=auth_service,
)
app.include_router(trainee_router)

# 5. Add restricted CORS middleware (override via VSP_CORS_ORIGINS comma-separated env var)
_cors_raw = os.environ.get(
    "VSP_CORS_ORIGINS",
    "http://127.0.0.1:8080,http://localhost:8080,http://127.0.0.1:8000,http://localhost:8000",
)
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

if __name__ == "__main__":
    import uvicorn
    host = os.environ.get("VSP_HOST", "127.0.0.1")
    port = int(os.environ.get("VSP_PORT", "8000"))
    dev_reload = os.environ.get("VSP_DEV_RELOAD", "false").strip().lower() in ("1", "true", "yes", "on")
    uvicorn.run("main:app", host=host, port=port, reload=dev_reload)
