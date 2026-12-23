"""Training Session Management and Deterministic Scoring Engine (Phase 7).

Manages operator training sessions, diagnostic evidence aggregation, objective evaluation,
and explainable scoring calculation.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from vsp5600.core.clock import SimulationClock
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.scenarios.engine import ScenarioEngine
from vsp5600.domain.training.models import (
    DiagnosticEvidence,
    TrainingScoreBreakdown,
    TrainingSession,
    TrainingSessionStatus,
)


class TrainingEngine:
    """Manages training sessions and calculates deterministic evaluation scores."""

    def __init__(
        self,
        scenario_engine: ScenarioEngine,
        fault_engine: FaultEngine,
        clock: SimulationClock,
    ):
        self.scenario_engine = scenario_engine
        self.fault_engine = fault_engine
        self.clock = clock
        self._sessions: Dict[str, TrainingSession] = {}
        self._session_seq: int = 0
        self._evidence_seq: int = 0

    def create_session(
        self,
        scenario_id: str,
        trainee_id: str,
        state_tree: CanonicalStateTree,
    ) -> TrainingSession:
        """Create a new training session starting from the given canonical state."""
        self._session_seq += 1
        session_id = f"SES-{self._session_seq:06d}"

        # Initialize scenario in scenario engine
        self.scenario_engine.initialize(scenario_id, state_tree, self.fault_engine, self.clock)

        session = TrainingSession(
            session_id=session_id,
            scenario_id=scenario_id,
            trainee_id=trainee_id,
            status=TrainingSessionStatus.READY,
            start_sim_time=self.clock.now(),
            initial_state_hash=SnapshotEngine.compute_state_hash(state_tree),
        )
        self._sessions[session_id] = session
        return session

    def start_session(self, session_id: str) -> TrainingSession:
        """Start execution of a training session."""
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError(f"Training session not found: {session_id}")
        if session.status != TrainingSessionStatus.READY:
            raise RuntimeError(f"Cannot start session in status {session.status}")

        self.scenario_engine.start()
        session.status = TrainingSessionStatus.RUNNING
        return session

    def record_session_action(
        self,
        session_id: str,
        interface: str,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record an action during training and check scenario compliance."""
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError(f"Training session not found: {session_id}")
        if session.status != TrainingSessionStatus.RUNNING:
            raise RuntimeError(f"Session is not running: {session.status}")

        action_entry = self.scenario_engine.record_action(interface, operation, details)
        session.action_count += 1
        if action_entry.get("classification") == "FORBIDDEN":
            session.violations_count += 1

        return action_entry

    def collect_evidence(
        self,
        session_id: str,
        evidence_type: str,
        resource_id: str,
        data: Dict[str, Any],
    ) -> DiagnosticEvidence:
        """Log diagnostic evidence identified by trainee or system telemetry."""
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError(f"Training session not found: {session_id}")

        self._evidence_seq += 1
        evidence = DiagnosticEvidence(
            evidence_id=f"EVD-{self._evidence_seq:06d}",
            simulation_time=self.clock.now(),
            evidence_type=evidence_type,
            resource_id=resource_id,
            data=data,
        )
        session.evidence_collected.append(evidence)
        return evidence

    def evaluate_session(self, session_id: str, state_tree: CanonicalStateTree) -> TrainingScoreBreakdown:
        """Evaluate session completion and return deterministic score breakdown."""
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError(f"Training session not found: {session_id}")

        objectives = self.scenario_engine.evaluate_objectives()
        total_obj_points = sum(o.points for o in objectives) or 100
        earned_obj_points = sum(o.points for o in objectives if o.completed)

        # Base objective score (max 70)
        obj_score_normalized = int((earned_obj_points / total_obj_points) * 70)
        explanation: List[str] = [
            f"Objectives completed: {sum(1 for o in objectives if o.completed)}/{len(objectives)} ({obj_score_normalized}/70 pts)"
        ]

        # Recovery verification score (max 15)
        recovery_score = 0
        recovery_objs = [o for o in objectives if o.evaluation_type == "RECOVERY_VERIFIED"]
        if recovery_objs and all(o.completed for o in recovery_objs):
            recovery_score = 15
            explanation.append("All recovery procedures verified successfully (+15 pts)")
        elif not recovery_objs and earned_obj_points == total_obj_points:
            recovery_score = 15
            explanation.append("No active faults remaining upon completion (+15 pts)")

        # Diagnostic accuracy score (max 15)
        diagnostic_score = 0
        if session.violations_count == 0:
            diagnostic_score = 15
            explanation.append("Zero procedural or safety violations (+15 pts)")
        else:
            explanation.append(f"{session.violations_count} procedural violation(s) observed (0/15 diagnostic pts)")

        # Action penalty (-10 per violation)
        action_penalty = session.violations_count * 10
        if action_penalty > 0:
            explanation.append(f"Action penalty applied (-{action_penalty} pts)")

        # Time efficiency bonus (max 5)
        time_bonus = 0
        elapsed = self.clock.now() - session.start_sim_time
        max_time = self.scenario_engine.current_scenario.safety_limits.get("max_sim_seconds", 7200)
        if elapsed < (max_time // 2) and earned_obj_points == total_obj_points:
            time_bonus = 5
            explanation.append(f"Completed efficiently in {elapsed}s simulation time (+5 pts bonus)")

        # Calculate final total
        raw_total = obj_score_normalized + recovery_score + diagnostic_score - action_penalty + time_bonus
        final_total = max(0, min(100, raw_total))
        explanation.append(f"Final Score: {final_total}/100")

        score = TrainingScoreBreakdown(
            objective_score=obj_score_normalized,
            max_objective_score=70,
            recovery_score=recovery_score,
            diagnostic_accuracy_score=diagnostic_score,
            action_penalty=action_penalty,
            time_bonus=time_bonus,
            total_score=final_total,
            explanation=explanation,
        )

        session.score_breakdown = score
        session.end_sim_time = self.clock.now()
        session.final_state_hash = SnapshotEngine.compute_state_hash(state_tree)
        session.status = TrainingSessionStatus.COMPLETED if final_total >= 70 else TrainingSessionStatus.FAILED

        return score

    def get_session(self, session_id: str) -> Optional[TrainingSession]:
        """Retrieve training session record."""
        return self._sessions.get(session_id)

    def list_sessions(self) -> List[Dict[str, Any]]:
        """List summary of all training sessions."""
        return [s.to_dict() for s in self._sessions.values()]
