"""Fault Registry and Metadata Catalog for VSP 5600 Simulator.

Maintains definitions, parameter validation rules, and authoritative manual references
for all supported fault types.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from vsp5600.core.errors import PreconditionError, SyntaxValidationError
from vsp5600.domain.faults.models import (
    FaultDomain,
    FaultRecoveryType,
    FaultSeverity,
    FaultType,
    InjectedFault,
)


@dataclass(frozen=True)
class FaultDefinition:
    """Definition of a supported fault archetype in the simulator."""
    fault_type: FaultType
    domain: FaultDomain
    name: str
    description: str
    target_resource_type: str
    severity: FaultSeverity
    default_recovery_type: FaultRecoveryType
    source_document: str
    page_reference: str
    documented_effects: List[str]
    allowed_parameters: List[str] = field(default_factory=list)
    required_parameters: List[str] = field(default_factory=list)


class FaultRegistry:
    """Central catalog and validator for all supported fault types."""

    def __init__(self):
        self._definitions: Dict[FaultType, FaultDefinition] = {}
        self._init_default_catalog()

    def _init_default_catalog(self) -> None:
        # Hardware Faults
        self.register(FaultDefinition(
            fault_type=FaultType.DRIVE_FAILURE,
            domain=FaultDomain.HARDWARE,
            name="Physical Drive Failure",
            description="Simulates head crash, media error, or unrecoverable read failure on a physical drive",
            target_resource_type="DRIVE",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.OPERATOR,
            source_document="Provisioning Guide MK-98RD9018",
            page_reference="p. 50",
            documented_effects=["Parity group transitions to DEGRADED", "Drive status becomes BLOCKED"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.CONTROLLER_FAILURE,
            domain=FaultDomain.HARDWARE,
            name="Controller / Cluster Node Failure",
            description="Simulates microprocessor or cache board failure on Controller Cluster (CTL1/CTL2)",
            target_resource_type="CONTROLLER",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="Hardware Guide MK-98RD9017",
            page_reference="p. 34",
            documented_effects=["Affected cluster paths transition to BLOCKED", "Surviving controller handles all host I/O"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.PORT_FAILURE,
            domain=FaultDomain.HARDWARE,
            name="Fibre Channel Port Failure",
            description="Simulates physical transceiver / SFP failure on a frontend or backend port",
            target_resource_type="PORT",
            severity=FaultSeverity.WARNING,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="Hardware Guide MK-98RD9017",
            page_reference="p. 62",
            documented_effects=["Port status becomes BLOCKED", "Paths using this port transition to DEAD"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.POWER_SUPPLY_FAILURE,
            domain=FaultDomain.HARDWARE,
            name="Power Supply Unit Failure",
            description="Simulates redundant power supply unit (PSU) loss in controller chassis",
            target_resource_type="CHASSIS",
            severity=FaultSeverity.WARNING,
            default_recovery_type=FaultRecoveryType.OPERATOR,
            source_document="Hardware Guide MK-98RD9013-10",
            page_reference="p. 30-33",
            documented_effects=["Chassis power redundancy lost", "Chassis status transitions to DEGRADED"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.FAN_FAILURE,
            domain=FaultDomain.HARDWARE,
            name="Cooling Fan Module Failure",
            description="Simulates redundant cooling fan module failure in controller chassis",
            target_resource_type="CHASSIS",
            severity=FaultSeverity.WARNING,
            default_recovery_type=FaultRecoveryType.OPERATOR,
            source_document="Hardware Guide MK-98RD9013-10",
            page_reference="p. 30-33",
            documented_effects=["Chassis cooling redundancy lost", "Chassis status transitions to DEGRADED"]
        ))

        # Storage Faults
        self.register(FaultDefinition(
            fault_type=FaultType.PARITY_GROUP_DEGRADED,
            domain=FaultDomain.STORAGE,
            name="Parity Group Degraded",
            description="Parity group has one or more missing/failed drives operating on parity calculation",
            target_resource_type="PARITY_GROUP",
            severity=FaultSeverity.WARNING,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="Provisioning Guide MK-98RD9018",
            page_reference="p. 48",
            documented_effects=["Parity group status is DEGRADED"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.PARITY_GROUP_BLOCKED,
            domain=FaultDomain.STORAGE,
            name="Parity Group Blocked",
            description="Parity group has exceeded RAID fault tolerance and is blocked",
            target_resource_type="PARITY_GROUP",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="Provisioning Guide MK-98RD9015-13",
            page_reference="p. 88-98",
            documented_effects=["Parity group status is BLOCKED"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.POOL_BLOCKED,
            domain=FaultDomain.STORAGE,
            name="Storage Pool Blocked",
            description="Dynamic Provisioning pool is administratively or internally blocked",
            target_resource_type="POOL",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.OPERATOR_COMMAND,
            source_document="Provisioning Guide MK-98RD9015-13",
            page_reference="p. 206-215",
            documented_effects=["Pool status is BLOCKED"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.POOL_DEPLETED,
            domain=FaultDomain.STORAGE,
            name="Dynamic Provisioning Pool Depletion",
            description="Dynamic Provisioning pool reaches 100% capacity; new chunk allocations fail",
            target_resource_type="POOL",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.OPERATOR_COMMAND,
            source_document="Provisioning Guide MK-98RD9018",
            page_reference="p. 82",
            documented_effects=["Pool status is DEPLETED", "Write operations on thin LDEVs needing new chunks fail"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.LDEV_BLOCKED,
            domain=FaultDomain.STORAGE,
            name="LDEV Blocked",
            description="Logical Device administratively or internally set to Blockade (BLK) status",
            target_resource_type="LDEV",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.OPERATOR_COMMAND,
            source_document="Provisioning Guide MK-98RD9018",
            page_reference="p. 74",
            documented_effects=["LDEV status is BLK", "Host read/write rejected with Check Condition"]
        ))

        # Connectivity Faults
        self.register(FaultDefinition(
            fault_type=FaultType.FC_PORT_LINK_DOWN,
            domain=FaultDomain.CONNECTIVITY,
            name="Fibre Channel Port Link Down",
            description="Simulates link-down signal loss on a frontend Fibre Channel port",
            target_resource_type="PORT",
            severity=FaultSeverity.WARNING,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="Provisioning Guide MK-98RD9018",
            page_reference="p. 94",
            documented_effects=["Port link state transitions to DOWN", "Active multipath sessions failover"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.HOST_PATH_FAILED,
            domain=FaultDomain.CONNECTIVITY,
            name="Host LUN Path Failure",
            description="Host initiator path to target port is severed",
            target_resource_type="LUN_PATH",
            severity=FaultSeverity.WARNING,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="Provisioning Guide MK-98RD9018",
            page_reference="p. 102",
            documented_effects=["Logical path status becomes FAILED", "Multipath state transitions to DEGRADED"]
        ))

        # Replication Faults
        self.register(FaultDefinition(
            fault_type=FaultType.TC_REMOTE_PATH_FAILED,
            domain=FaultDomain.REPLICATION,
            name="TrueCopy Remote Path Failure",
            description="Simulates link severance on an inter-storage remote replication path",
            target_resource_type="REMOTE_PATH",
            severity=FaultSeverity.WARNING,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="TrueCopy User Guide MK-98RD9022",
            page_reference="p. 42",
            documented_effects=["Remote path status becomes FAILED", "If active paths < min_paths, pair transitions to PSUS/PSUE"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.TC_MIN_PATHS_VIOLATION,
            domain=FaultDomain.REPLICATION,
            name="TrueCopy Minimum Paths Violation",
            description="Remote path group drops below minimum healthy path threshold",
            target_resource_type="REMOTE_PATH",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="TrueCopy User Guide MK-98RD9022-08",
            page_reference="p. 32",
            documented_effects=["Dependent TrueCopy pairs transition to PSUE"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.UR_JOURNAL_FULL,
            domain=FaultDomain.REPLICATION,
            name="Universal Replicator Journal Full Overflow",
            description="UR journal buffer reaches capacity limit and overflow timer expires",
            target_resource_type="UR_JOURNAL",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.OPERATOR_COMMAND,
            source_document="Universal Replicator User Guide MK-98RD9023",
            page_reference="p. 52",
            documented_effects=["Journal status becomes HALTED/HOLD", "Associated UR pairs transition to PFUS/PSUE"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.GAD_QUORUM_COMM_LOST,
            domain=FaultDomain.REPLICATION,
            name="GAD Quorum Disk Heartbeat Loss",
            description="Heartbeat communication timeout with GAD witness/quorum disk",
            target_resource_type="GAD_QUORUM",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.SIMULATOR_CONTROL,
            source_document="Global-Active Device User Guide MK-98RD9024",
            page_reference="p. 44",
            documented_effects=["Quorum disk status becomes COMM_LOST", "Site arbitration shifts to primary bias"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.TI_POOL_FULL,
            domain=FaultDomain.REPLICATION,
            name="Thin Image Snapshot Pool Depletion",
            description="Thin Image snapshot pool runs out of available CoW chunk pages",
            target_resource_type="POOL",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.OPERATOR_COMMAND,
            source_document="Thin Image User Guide MK-98RD9020",
            page_reference="p. 56",
            documented_effects=["Thin Image pairs transition to PFUL or PFUS", "New CoW snapshots cannot be split"]
        ))
        self.register(FaultDefinition(
            fault_type=FaultType.SI_SUSPEND_ERROR,
            domain=FaultDomain.REPLICATION,
            name="ShadowImage Suspended Error (PSUE)",
            description="ShadowImage internal differential copy or track synchronization failure",
            target_resource_type="SI_PAIR",
            severity=FaultSeverity.CRITICAL,
            default_recovery_type=FaultRecoveryType.OPERATOR_COMMAND,
            source_document="ShadowImage User Guide MK-98RD9021",
            page_reference="p. 77",
            documented_effects=["Pair status transitions to PSUE", "S-VOL read/write host access is blocked"]
        ))

    def register(self, definition: FaultDefinition) -> None:
        """Registers a fault definition in the catalog."""
        self._definitions[definition.fault_type] = definition

    def get_definition(self, fault_type: FaultType) -> FaultDefinition:
        """Retrieves the fault definition by type."""
        if fault_type not in self._definitions:
            raise SyntaxValidationError(f"Unknown fault type: '{fault_type}'")
        return self._definitions[fault_type]

    def list_definitions(self) -> List[FaultDefinition]:
        """Lists all registered fault definitions."""
        return list(self._definitions.values())

    def validate_fault_request(
        self,
        fault_type: FaultType,
        target_id: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> None:
        """Validates that a fault injection request complies with catalog rules."""
        defn = self.get_definition(fault_type)
        if not target_id:
            raise PreconditionError(f"Target ID required for fault '{fault_type.value}'")

        params = parameters or {}
        for req in defn.required_parameters:
            if req not in params:
                raise PreconditionError(f"Missing required parameter '{req}' for fault '{fault_type.value}'")
