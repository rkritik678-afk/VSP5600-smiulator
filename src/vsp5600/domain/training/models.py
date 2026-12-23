"""Training Session and Scoring Data Models for VSP 5600 Simulator (Phase 7).

Structured models for training sessions, diagnostic evidence, scoring breakdown,
and explainable evaluation reports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class TrainingSessionStatus(str, Enum):
    """Simulator training session lifecycle status."""

    CREATED = "CREATED"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABORTED = "ABORTED"


@dataclass
class DiagnosticEvidence:
    """Diagnostic telemetry and audit evidence collected during training."""

    evidence_id: str
    simulation_time: int
    evidence_type: str  # "FAULT", "EVENT", "ALERT", "AUDIT", "STATE_DIFF"
    resource_id: str
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "simulation_time": self.simulation_time,
            "evidence_type": self.evidence_type,
            "resource_id": self.resource_id,
            "data": self.data,
        }


@dataclass
class TrainingScoreBreakdown:
    """Explainable training score evaluation breakdown."""

    objective_score: int
    max_objective_score: int
    recovery_score: int
    diagnostic_accuracy_score: int
    action_penalty: int
    time_bonus: int
    total_score: int  # Normalized 0..100
    explanation: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "objective_score": self.objective_score,
            "max_objective_score": self.max_objective_score,
            "recovery_score": self.recovery_score,
            "diagnostic_accuracy_score": self.diagnostic_accuracy_score,
            "action_penalty": self.action_penalty,
            "time_bonus": self.time_bonus,
            "total_score": self.total_score,
            "explanation": self.explanation,
        }


@dataclass
class TrainingSession:
    """Represents a student/operator training session."""

    session_id: str
    scenario_id: str
    trainee_id: str
    status: TrainingSessionStatus = TrainingSessionStatus.CREATED
    start_sim_time: int = 0
    end_sim_time: Optional[int] = None
    initial_state_hash: str = ""
    final_state_hash: Optional[str] = None
    action_count: int = 0
    violations_count: int = 0
    evidence_collected: List[DiagnosticEvidence] = field(default_factory=list)
    score_breakdown: Optional[TrainingScoreBreakdown] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "scenario_id": self.scenario_id,
            "trainee_id": self.trainee_id,
            "status": self.status.value,
            "start_sim_time": self.start_sim_time,
            "end_sim_time": self.end_sim_time,
            "initial_state_hash": self.initial_state_hash,
            "final_state_hash": self.final_state_hash,
            "action_count": self.action_count,
            "violations_count": self.violations_count,
            "evidence_count": len(self.evidence_collected),
            "score": self.score_breakdown.to_dict() if self.score_breakdown else None,
        }
