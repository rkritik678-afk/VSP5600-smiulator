"""Operational Health Read Model, Alerts, and Monitoring Data Structures.

Preserves the principle:
- Monitoring is a pure read-model derived from canonical state and event streams.
- Rebuildable deterministically from canonical state.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class HealthStatus(str, Enum):
    """Component and system overall health status."""
    NORMAL = "NORMAL"
    DEGRADED = "DEGRADED"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class AlertSeverity(str, Enum):
    """Monitoring alert severity."""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass
class Alert:
    """Canonical active/historical operational alert."""
    alert_id: str
    alert_type: str
    severity: AlertSeverity
    resource_type: str
    resource_id: str
    message: str
    triggered_at: float
    cleared_at: Optional[float] = None
    is_active: bool = True
    is_acknowledged: bool = False
    source_sim_code: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "alert_type": self.alert_type,
            "severity": self.severity.value,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "message": self.message,
            "triggered_at": self.triggered_at,
            "cleared_at": self.cleared_at,
            "is_active": self.is_active,
            "is_acknowledged": self.is_acknowledged,
            "source_sim_code": self.source_sim_code,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Alert":
        return cls(
            alert_id=data["alert_id"],
            alert_type=data["alert_type"],
            severity=AlertSeverity(data.get("severity", "WARNING")),
            resource_type=data["resource_type"],
            resource_id=data["resource_id"],
            message=data["message"],
            triggered_at=data["triggered_at"],
            cleared_at=data.get("cleared_at"),
            is_active=data.get("is_active", True),
            is_acknowledged=data.get("is_acknowledged", False),
            source_sim_code=data.get("source_sim_code"),
            metadata=dict(data.get("metadata", {})),
        )


@dataclass
class ComponentHealthSummary:
    """Health summary of a logical subsystem."""
    subsystem: str
    status: HealthStatus
    total_resources: int
    healthy_resources: int
    degraded_resources: int
    failed_resources: int
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "subsystem": self.subsystem,
            "status": self.status.value,
            "total_resources": self.total_resources,
            "healthy_resources": self.healthy_resources,
            "degraded_resources": self.degraded_resources,
            "failed_resources": self.failed_resources,
            "issues": list(self.issues),
        }


@dataclass
class OperationalHealthReport:
    """Comprehensive read-model representing storage array operational health."""
    system_status: HealthStatus
    simulation_time: float
    hardware: ComponentHealthSummary
    storage: ComponentHealthSummary
    connectivity: ComponentHealthSummary
    replication: ComponentHealthSummary
    active_faults_count: int
    active_alerts_count: int
    active_alerts: List[Alert] = field(default_factory=list)
    recent_events_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "system_status": self.system_status.value,
            "simulation_time": self.simulation_time,
            "hardware": self.hardware.to_dict(),
            "storage": self.storage.to_dict(),
            "connectivity": self.connectivity.to_dict(),
            "replication": self.replication.to_dict(),
            "active_faults_count": self.active_faults_count,
            "active_alerts_count": self.active_alerts_count,
            "active_alerts": [a.to_dict() for a in self.active_alerts],
            "recent_events_count": self.recent_events_count,
        }
