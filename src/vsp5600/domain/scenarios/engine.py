"""Deterministic Scenario Execution Engine for VSP 5600 Simulator (Phase 7).

Manages scenario lifecycle (READY -> RUNNING -> COMPLETED/FAILED/ABORTED), timeline-driven
fault dispatch, action compliance (allowed/forbidden tracking), and safety limits.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from vsp5600.core.clock import SimulationClock
from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.events.models import EventClassification, SimulatorEvent, SimulatorEventBus
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultType
from vsp5600.domain.scenarios.models import (
    ActionClassification,
    ScenarioDefinition,
    ScenarioObjective,
    ScenarioState,
)
from vsp5600.domain.scenarios.registry import ScenarioRegistry


class ScenarioEngine:
    """Executes training scenarios deterministically against the canonical state."""

    def __init__(
        self,
        registry: Optional[ScenarioRegistry] = None,
        event_bus: Optional[SimulatorEventBus] = None,
    ):
        self.registry = registry or ScenarioRegistry()
        self.event_bus = event_bus or SimulatorEventBus()
        self.current_scenario: Optional[ScenarioDefinition] = None
        self.state: ScenarioState = ScenarioState.DRAFT
        self.state_tree: Optional[CanonicalStateTree] = None
        self.fault_engine: Optional[FaultEngine] = None
        self.clock: Optional[SimulationClock] = None
        self.start_sim_time: int = 0
        self.action_history: List[Dict[str, Any]] = []
        self.violations: List[Dict[str, Any]] = []

    def initialize(
        self,
        scenario_id: str,
        state_tree: CanonicalStateTree,
        fault_engine: FaultEngine,
        clock: SimulationClock,
    ) -> ScenarioDefinition:
        """Initialize a scenario from the registry against the target array state."""
        scn = self.registry.get_scenario(scenario_id)
        if not scn:
            raise ValueError(f"Scenario not found: {scenario_id}")

        self.current_scenario = scn
        self.state_tree = state_tree
        self.fault_engine = fault_engine
        self.clock = clock
        self.start_sim_time = clock.now()
        self.action_history.clear()
        self.violations.clear()
        self.state = ScenarioState.READY

        return self.current_scenario

    def start(self) -> None:
        """Start scenario execution."""
        if self.state != ScenarioState.READY:
            raise RuntimeError(f"Cannot start scenario in state {self.state}")
        self.state = ScenarioState.RUNNING

        self.event_bus.publish(
            SimulatorEvent(
                event_id=f"EVT-SCN-START-{self.current_scenario.scenario_id}",
                simulation_time=self.clock.now(),
                event_type="SCENARIO_STARTED",
                classification=EventClassification.TRAINING_ALERT,
                resource_type="SCENARIO",
                resource_id=self.current_scenario.scenario_id,
                description=f"Scenario '{self.current_scenario.title}' started",
            )
        )

        # Check for offset 0 timeline events
        self._check_timeline_events()

    def record_action(
        self,
        interface: str,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record and validate an action against scenario rules."""
        if self.state != ScenarioState.RUNNING:
            raise RuntimeError(f"Cannot record actions when scenario is {self.state}")

        details = details or {}
        now = self.clock.now()

        # Check safety limits
        max_actions = self.current_scenario.safety_limits.get("max_actions", 500)
        if len(self.action_history) >= max_actions:
            self.state = ScenarioState.FAILED
            raise RuntimeError(f"Scenario safety limit exceeded: max_actions ({max_actions})")

        # Evaluate allowed / forbidden classification
        classification = ActionClassification.ALLOWED
        if operation in self.current_scenario.forbidden_actions:
            classification = ActionClassification.FORBIDDEN
            violation = {
                "action": operation,
                "interface": interface,
                "simulation_time": now,
                "reason": "Forbidden action executed",
            }
            self.violations.append(violation)
        elif self.current_scenario.allowed_actions and operation not in self.current_scenario.allowed_actions:
            classification = ActionClassification.OPTIONAL

        action_entry = {
            "action_id": f"ACT-{len(self.action_history) + 1:04d}",
            "simulation_time": now,
            "interface": interface,
            "operation": operation,
            "details": details,
            "classification": classification.value,
        }
        self.action_history.append(action_entry)

        # Re-evaluate objectives after action
        self.evaluate_objectives()

        return action_entry

    def advance_time(self, delta_seconds: int) -> int:
        """Advance simulation clock and trigger scheduled timeline events."""
        if self.state != ScenarioState.RUNNING:
            raise RuntimeError(f"Cannot advance time when scenario is {self.state}")

        self.clock.advance(delta_seconds)
        now = self.clock.now()

        # Check safety limits
        max_sim_seconds = self.current_scenario.safety_limits.get("max_sim_seconds", 7200)
        if (now - self.start_sim_time) > max_sim_seconds:
            self.state = ScenarioState.FAILED
            raise RuntimeError(f"Scenario safety limit exceeded: max_sim_seconds ({max_sim_seconds})")

        self._check_timeline_events()
        self.evaluate_objectives()

        return now

    def _check_timeline_events(self) -> None:
        """Evaluate timeline events against elapsed simulation time."""
        if not self.current_scenario or not self.fault_engine:
            return

        elapsed = self.clock.now() - self.start_sim_time
        for event in self.current_scenario.timeline:
            if not event.executed and event.time_offset_seconds <= elapsed:
                if event.action_type == "INJECT_FAULT":
                    payload = event.payload
                    ft = payload["fault_type"]
                    if isinstance(ft, str):
                        ft = FaultType(ft)
                    self.fault_engine.inject_fault(
                        fault_type=ft,
                        target_id=str(payload["target_id"]),
                        severity=payload.get("severity"),
                    )
                elif event.action_type == "SIMULATOR_EVENT":
                    self.event_bus.publish(
                        SimulatorEvent(
                            event_id=f"EVT-TIMELINE-{event.time_offset_seconds}",
                            simulation_time=self.clock.now(),
                            event_type="SCENARIO_EVENT",
                            classification=EventClassification.SIMULATOR_EVENT,
                            resource_type="SCENARIO",
                            resource_id=self.current_scenario.scenario_id,
                            description=str(event.payload.get("description", "Timeline event triggered")),
                        )
                    )
                event.executed = True

    def evaluate_objectives(self) -> List[ScenarioObjective]:
        """Evaluate machine-evaluable objectives against canonical state and fault state."""
        if not self.current_scenario or not self.state_tree:
            return []

        for obj in self.current_scenario.objectives:
            if obj.completed:
                continue

            # Evaluate based on type
            if obj.evaluation_type in ("CANONICAL_STATE", "RECOVERY_VERIFIED"):
                cond = obj.expected_condition
                target = obj.target_resource or ""

                if target.startswith("parity_group:"):
                    pg_id = target.split(":", 1)[1]
                    pg = self.state_tree.storage.parity_groups.get(pg_id)
                    if pg:
                        match = True
                        for k, v in cond.items():
                            if getattr(pg, k, None) != v and pg.status.value != v:
                                match = False
                        if match:
                            obj.completed = True
                            obj.completion_time = self.clock.now()

                elif target.startswith("drive:"):
                    drive_id = target.split(":", 1)[1]
                    # Check fault state or drive state
                    active_faults = self.fault_engine.get_active_faults()
                    has_fault = any(f.target_id == drive_id for f in active_faults)
                    if cond.get("status") == "NORMAL" and not has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()
                    elif cond.get("status") == "FAILED" and has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()

                elif target.startswith("port:"):
                    port_id = target.split(":", 1)[1]
                    port = self.state_tree.connectivity.ports.get(port_id)
                    if port:
                        expected_st = cond.get("status")
                        if expected_st and (port.state.value == expected_st or port.state == expected_st):
                            obj.completed = True
                            obj.completion_time = self.clock.now()

                elif target.startswith("si_pair:") or target.startswith("tc_pair:"):
                    # Check active faults on pair or canonical status
                    active_faults = self.fault_engine.get_active_faults()
                    target_id = target.split(":", 1)[1]
                    has_fault = any(f.target_id == target_id for f in active_faults)
                    if cond.get("status") == "PSUS" and has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()
                    elif cond.get("status") == "PAIR" and not has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()

                elif target.startswith("quorum:"):
                    quorum_id = target.split(":", 1)[1]
                    active_faults = self.fault_engine.get_active_faults()
                    has_fault = any(f.target_id == quorum_id for f in active_faults)
                    if cond.get("status") == "ERROR" and has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()
                    elif cond.get("status") == "NORMAL" and not has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()

                elif target.startswith("gad_pair:"):
                    active_faults = self.fault_engine.get_active_faults()
                    if cond.get("quorum_status") == "NORMAL" and not active_faults:
                        obj.completed = True
                        obj.completion_time = self.clock.now()

                elif target.startswith("ur_journal:"):
                    jnl_id = target.split(":", 1)[1]
                    active_faults = self.fault_engine.get_active_faults()
                    has_fault = any(f.target_id == jnl_id for f in active_faults)
                    if cond.get("usage_alert") == "WARNING" and has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()
                    elif cond.get("usage_alert") == "NORMAL" and not has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()

                elif target.startswith("pool:"):
                    pool_id = target.split(":", 1)[1]
                    active_faults = self.fault_engine.get_active_faults()
                    has_fault = any(f.target_id == pool_id for f in active_faults)
                    if cond.get("warning_alert") is True and has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()
                    elif cond.get("warning_alert") is False and not has_fault:
                        obj.completed = True
                        obj.completion_time = self.clock.now()

        # Check if all objectives are completed
        if self.current_scenario.objectives and all(o.completed for o in self.current_scenario.objectives):
            self.state = ScenarioState.COMPLETED

        return self.current_scenario.objectives

    def complete(self) -> ScenarioState:
        """Mark scenario as complete if all objectives met or terminate."""
        self.evaluate_objectives()
        if all(o.completed for o in self.current_scenario.objectives):
            self.state = ScenarioState.COMPLETED
        else:
            self.state = ScenarioState.FAILED
        return self.state
