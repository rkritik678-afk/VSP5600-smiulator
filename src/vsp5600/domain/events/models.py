"""Internal Event and Documented SIM (Service Information Message) Models.

Preserves the strict boundary between:
- OFFICIAL_HITACHI_SIM (Documented replication/hardware SIMs with source tracking)
- SIMULATOR_EVENT (Internal deterministic simulation event stream)
- TRAINING_ALERT (Educational/training diagnostic alerts)
- AUDIT_EVENT (Cryptographic/sequential transaction log entries)
"""

from dataclasses import dataclass, field
from enum import Enum
import time
from typing import Any, Dict, List, Optional


class EventClassification(str, Enum):
    """Source-of-truth reality classification."""
    OFFICIAL_HITACHI_SIM = "OFFICIAL_HITACHI_SIM"
    SIMULATOR_EVENT = "SIMULATOR_EVENT"
    TRAINING_ALERT = "TRAINING_ALERT"
    INTERNAL_EVENT = "INTERNAL_EVENT"


class EventSeverity(str, Enum):
    """Event severity levels."""
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class SimulatorEvent:
    """Canonical representation of an internal event within the simulation timeline."""
    event_id: str
    event_sequence: int = 0
    simulation_time: float = 0.0
    event_type: str = "GENERAL"
    source_component: str = "SIMULATOR"
    resource_type: str = ""
    resource_id: str = ""
    severity: EventSeverity = EventSeverity.INFO
    description: str = ""
    classification: EventClassification = EventClassification.SIMULATOR_EVENT
    previous_state: Optional[str] = None
    new_state: Optional[str] = None
    fault_id: Optional[str] = None
    transaction_id: Optional[str] = None
    operation_id: Optional[str] = None
    scenario_id: Optional[str] = None
    source_reference: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_sequence": self.event_sequence,
            "simulation_time": self.simulation_time,
            "event_type": self.event_type,
            "source_component": self.source_component,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "severity": self.severity.value if hasattr(self.severity, "value") else str(self.severity),
            "description": self.description,
            "classification": self.classification.value if hasattr(self.classification, "value") else str(self.classification),
            "previous_state": self.previous_state,
            "new_state": self.new_state,
            "fault_id": self.fault_id,
            "transaction_id": self.transaction_id,
            "operation_id": self.operation_id,
            "scenario_id": self.scenario_id,
            "source_reference": self.source_reference,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SimulatorEvent":
        sev = data.get("severity", "INFO")
        if isinstance(sev, str):
            sev = EventSeverity(sev)
        cls_type = data.get("classification", "SIMULATOR_EVENT")
        if isinstance(cls_type, str):
            cls_type = EventClassification(cls_type)
        return cls(
            event_id=data["event_id"],
            event_sequence=data.get("event_sequence", 0),
            simulation_time=data.get("simulation_time", 0.0),
            event_type=data.get("event_type", "GENERAL"),
            source_component=data.get("source_component", "SIMULATOR"),
            resource_type=data.get("resource_type", ""),
            resource_id=data.get("resource_id", ""),
            severity=sev,
            description=data.get("description", ""),
            classification=cls_type,
            previous_state=data.get("previous_state"),
            new_state=data.get("new_state"),
            fault_id=data.get("fault_id"),
            transaction_id=data.get("transaction_id"),
            operation_id=data.get("operation_id"),
            scenario_id=data.get("scenario_id"),
            source_reference=data.get("source_reference"),
            metadata=dict(data.get("metadata", {})),
        )


@dataclass(frozen=True)
class OfficialHitachiSim:
    """Documented Service Information Message from authoritative manuals.
    
    Hard Rule: Only official, documented SIM codes from Hitachi manuals are modeled here.
    GAP-004: System-wide SIM catalog remains a DOCUMENTATION_DEPENDENCY.
    """
    sim_code: str
    reference_code: str
    product: str
    description: str
    source_document: str
    page_reference: str
    trigger_condition: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sim_code": self.sim_code,
            "reference_code": self.reference_code,
            "product": self.product,
            "description": self.description,
            "source_document": self.source_document,
            "page_reference": self.page_reference,
            "trigger_condition": self.trigger_condition,
        }


# Authoritative documented replication SIMs (MK-98RD9022, MK-98RD9023, MK-98RD9024)
DOCUMENTED_SIM_CATALOG: Dict[str, OfficialHitachiSim] = {
    "SIM_TC_PATH_BLOCKED": OfficialHitachiSim(
        sim_code="2E31",
        reference_code="2310",
        product="TrueCopy",
        description="Remote path communication blocked or path group min_paths threshold violated",
        source_document="MK-98RD9022-08",
        page_reference="p. 88",
        trigger_condition="Remote path failure below min_paths threshold"
    ),
    "SIM_UR_JNL_FULL": OfficialHitachiSim(
        sim_code="2E31",
        reference_code="B9A0",
        product="Universal Replicator",
        description="Journal capacity reached overflow threshold or watch timer expired",
        source_document="MK-98RD9023-17",
        page_reference="p. 112",
        trigger_condition="UR journal overflow timer expired"
    ),
    "SIM_GAD_QUORUM_LOST": OfficialHitachiSim(
        sim_code="2E31",
        reference_code="9100",
        product="Global-Active Device",
        description="Quorum disk heartbeat communication timeout or disk inaccessible",
        source_document="MK-98RD9024-19",
        page_reference="p. 95",
        trigger_condition="Quorum disk read response guaranteed timer exceeded"
    ),
    "SIM_TI_POOL_FULL": OfficialHitachiSim(
        sim_code="2E31",
        reference_code="4100",
        product="Thin Image",
        description="Snapshot pool capacity exceeded depletion threshold (PFUL/PFUS)",
        source_document="MK-98RD9020-16",
        page_reference="p. 74",
        trigger_condition="Thin Image snapshot pool utilization reaches 100%"
    ),
}


class SimulatorEventBus:
    """Deterministic in-memory event bus and event log."""

    def __init__(self):
        self._events: List[SimulatorEvent] = []
        self._subscribers: List[Any] = []
        self._event_seq: int = 0

    def publish(self, event: SimulatorEvent) -> None:
        """Record and dispatch event deterministically."""
        self._event_seq += 1
        self._events.append(event)
        for sub in list(self._subscribers):
            try:
                sub(event)
            except Exception:
                pass

    def subscribe(self, callback: Any) -> None:
        """Add event subscriber callback."""
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: Any) -> None:
        """Remove subscriber callback."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def get_events(self, limit: Optional[int] = None) -> List[SimulatorEvent]:
        """Return published events."""
        if limit is not None:
            return list(self._events[-limit:])
        return list(self._events)

    def clear(self) -> None:
        """Clear event history."""
        self._events.clear()
        self._event_seq = 0

