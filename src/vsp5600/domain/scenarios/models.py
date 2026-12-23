"""Scenario Data Models for VSP 5600 Simulator (Phase 7).

Structured models for training scenarios, prerequisites, timeline events, machine-evaluable objectives,
action constraints, and safety limits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ScenarioState(str, Enum):
    """Simulator lifecycle state for training scenarios."""

    DRAFT = "DRAFT"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABORTED = "ABORTED"


class ActionClassification(str, Enum):
    """Classification of trainee actions within a scenario."""

    ALLOWED = "ALLOWED"
    OPTIONAL = "OPTIONAL"
    FORBIDDEN = "FORBIDDEN"


@dataclass
class ScenarioObjective:
    """Machine-evaluable training objective."""

    objective_id: str
    title: str
    description: str
    evaluation_type: str  # "CANONICAL_STATE", "DIAGNOSTIC_ROOT_CAUSE", "ACTION_HISTORY", "RECOVERY_VERIFIED"
    expected_condition: Dict[str, Any]
    target_resource: Optional[str] = None
    points: int = 100
    is_critical: bool = False
    completed: bool = False
    completion_time: Optional[int] = None
    evaluation_notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "objective_id": self.objective_id,
            "title": self.title,
            "description": self.description,
            "evaluation_type": self.evaluation_type,
            "expected_condition": self.expected_condition,
            "target_resource": self.target_resource,
            "points": self.points,
            "is_critical": self.is_critical,
            "completed": self.completed,
            "completion_time": self.completion_time,
            "evaluation_notes": self.evaluation_notes,
        }


@dataclass
class ScenarioTimelineEvent:
    """Scheduled fault or state trigger during a scenario."""

    time_offset_seconds: int
    action_type: str  # "INJECT_FAULT", "CLOCK_ADVANCE", "SIMULATOR_EVENT"
    payload: Dict[str, Any]
    executed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "time_offset_seconds": self.time_offset_seconds,
            "action_type": self.action_type,
            "payload": self.payload,
            "executed": self.executed,
        }


@dataclass
class ScenarioDefinition:
    """Structured training/diagnostic scenario definition."""

    scenario_id: str
    version: str
    title: str
    description: str
    difficulty: str  # "BEGINNER", "INTERMEDIATE", "ADVANCED"
    documentation_reference: str
    classification: str = "SIMULATOR_APPROXIMATION"
    prerequisites: List[str] = field(default_factory=list)
    initial_snapshot_id: Optional[str] = None
    timeline: List[ScenarioTimelineEvent] = field(default_factory=list)
    objectives: List[ScenarioObjective] = field(default_factory=list)
    allowed_actions: List[str] = field(default_factory=list)
    forbidden_actions: List[str] = field(default_factory=list)
    safety_limits: Dict[str, int] = field(
        default_factory=lambda: {
            "max_actions": 500,
            "max_sim_seconds": 7200,
            "max_events": 1000,
        }
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "version": self.version,
            "title": self.title,
            "description": self.description,
            "difficulty": self.difficulty,
            "documentation_reference": self.documentation_reference,
            "classification": self.classification,
            "prerequisites": self.prerequisites,
            "initial_snapshot_id": self.initial_snapshot_id,
            "timeline": [t.to_dict() for t in self.timeline],
            "objectives": [o.to_dict() for o in self.objectives],
            "allowed_actions": self.allowed_actions,
            "forbidden_actions": self.forbidden_actions,
            "safety_limits": self.safety_limits,
        }
