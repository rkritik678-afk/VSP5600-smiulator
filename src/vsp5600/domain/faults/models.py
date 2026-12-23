"""Domain Models for Fault Injection, Lifecycle, Propagation, and Recovery.

Follows strict reality boundary rules:
- Hardware, Storage, Connectivity, Replication, Security, and Interface fault types.
- Deterministic lifecycle states: SCHEDULED -> ARMED -> ACTIVE -> RECOVERING -> CLEARED -> ARCHIVED.
- Preserves single authoritative CanonicalStateTree.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class FaultDomain(str, Enum):
    """Domain of fault target."""
    HARDWARE = "HARDWARE"
    STORAGE = "STORAGE"
    CONNECTIVITY = "CONNECTIVITY"
    REPLICATION = "REPLICATION"
    SECURITY = "SECURITY"
    INTERFACE = "INTERFACE"


class FaultType(str, Enum):
    """Structured fault types supported by the VSP 5600 backend simulator."""
    # Hardware Faults
    DRIVE_FAILURE = "DRIVE_FAILURE"
    CONTROLLER_FAILURE = "CONTROLLER_FAILURE"
    PORT_FAILURE = "PORT_FAILURE"
    POWER_SUPPLY_FAILURE = "POWER_SUPPLY_FAILURE"
    FAN_FAILURE = "FAN_FAILURE"

    # Storage Faults
    PARITY_GROUP_DEGRADED = "PARITY_GROUP_DEGRADED"
    PARITY_GROUP_BLOCKED = "PARITY_GROUP_BLOCKED"
    POOL_DEPLETED = "POOL_DEPLETED"
    POOL_BLOCKED = "POOL_BLOCKED"
    LDEV_BLOCKED = "LDEV_BLOCKED"

    # Connectivity Faults
    FC_PORT_LINK_DOWN = "FC_PORT_LINK_DOWN"
    HOST_PATH_FAILED = "HOST_PATH_FAILED"
    LUN_VISIBILITY_LOSS = "LUN_VISIBILITY_LOSS"

    # Replication Faults
    TC_REMOTE_PATH_FAILED = "TC_REMOTE_PATH_FAILED"
    TC_MIN_PATHS_VIOLATION = "TC_MIN_PATHS_VIOLATION"
    UR_JOURNAL_FULL = "UR_JOURNAL_FULL"
    UR_REMOTE_PATH_FAILED = "UR_REMOTE_PATH_FAILED"
    GAD_QUORUM_COMM_LOST = "GAD_QUORUM_COMM_LOST"
    GAD_REMOTE_PATH_FAILED = "GAD_REMOTE_PATH_FAILED"
    TI_POOL_FULL = "TI_POOL_FULL"
    SI_SUSPEND_ERROR = "SI_SUSPEND_ERROR"

    # Security Faults
    USER_ACCOUNT_LOCKED = "USER_ACCOUNT_LOCKED"
    SESSION_INVALIDATED = "SESSION_INVALIDATED"

    # Interface Faults
    RESOURCE_LOCK_CONTENTION = "RESOURCE_LOCK_CONTENTION"
    SIMULATOR_ERROR_INJECTION = "SIMULATOR_ERROR_INJECTION"


class FaultSeverity(str, Enum):
    """Simulator internal severity classification."""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class FaultLifecycleState(str, Enum):
    """Lifecycle states of an injected fault."""
    SCHEDULED = "SCHEDULED"   # Scheduled to activate at future simulation time
    ARMED = "ARMED"           # Waiting for trigger condition or timer
    ACTIVE = "ACTIVE"         # Actively applied to canonical state
    RECOVERING = "RECOVERING" # In process of operator or automatic recovery
    CLEARED = "CLEARED"       # Fault cleared; normal state restored
    ARCHIVED = "ARCHIVED"     # Historical record retained for replay/scoring


class FaultRecoveryType(str, Enum):
    """How the fault can be resolved."""
    OPERATOR = "OPERATOR"
    OPERATOR_COMMAND = "OPERATOR_COMMAND"   # Resolved via standard CCI/REST recovery action
    SIMULATOR_CONTROL = "SIMULATOR_CONTROL" # Resolved explicitly via /sim/v1/faults recovery
    AUTOMATIC = "AUTOMATIC"                 # Resolves after duration or self-healing


@dataclass
class InjectedFault:
    """Canonical representation of an injected fault instance."""
    fault_id: str
    fault_type: FaultType
    domain: FaultDomain
    target_type: str                         # e.g., "DRIVE", "PORT", "LDEV", "UR_JOURNAL", "GAD_QUORUM"
    target_id: str                           # e.g., "DKU-0-0-1", "CL1-A", "0x0001", "5", "0"
    severity: FaultSeverity = FaultSeverity.CRITICAL
    state: FaultLifecycleState = FaultLifecycleState.ACTIVE
    trigger_time: float = 0.0
    duration: Optional[float] = None
    cleared_at: Optional[float] = None
    recovery_type: FaultRecoveryType = FaultRecoveryType.OPERATOR_COMMAND
    parameters: Dict[str, Any] = field(default_factory=dict)
    propagated_effects: List[str] = field(default_factory=list)
    description: str = ""
    scenario_id: Optional[str] = None
    source_reference: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fault_id": self.fault_id,
            "fault_type": self.fault_type.value if hasattr(self.fault_type, "value") else str(self.fault_type),
            "domain": self.domain.value if hasattr(self.domain, "value") else str(self.domain),
            "target_type": self.target_type,
            "target_id": self.target_id,
            "severity": self.severity.value if hasattr(self.severity, "value") else str(self.severity),
            "state": self.state.value if hasattr(self.state, "value") else str(self.state),
            "trigger_time": self.trigger_time,
            "duration": self.duration,
            "cleared_at": self.cleared_at,
            "recovery_type": self.recovery_type.value if hasattr(self.recovery_type, "value") else str(self.recovery_type),
            "parameters": dict(self.parameters),
            "propagated_effects": list(self.propagated_effects),
            "description": self.description,
            "scenario_id": self.scenario_id,
            "source_reference": self.source_reference,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InjectedFault":
        return cls(
            fault_id=data["fault_id"],
            fault_type=FaultType(data["fault_type"]),
            domain=FaultDomain(data.get("domain", FaultDomain.HARDWARE.value)),
            target_type=data["target_type"],
            target_id=data["target_id"],
            severity=FaultSeverity(data.get("severity", "CRITICAL")),
            state=FaultLifecycleState(data.get("state", "ACTIVE")),
            trigger_time=data.get("trigger_time", 0.0),
            duration=data.get("duration"),
            cleared_at=data.get("cleared_at"),
            recovery_type=FaultRecoveryType(data.get("recovery_type", "OPERATOR_COMMAND")),
            parameters=dict(data.get("parameters", {})),
            propagated_effects=list(data.get("propagated_effects", [])),
            description=data.get("description", ""),
            scenario_id=data.get("scenario_id"),
            source_reference=data.get("source_reference"),
        )
