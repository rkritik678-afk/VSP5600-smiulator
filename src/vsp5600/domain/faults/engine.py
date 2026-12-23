"""Deterministic Fault Injection, Lifecycle, Propagation, and Recovery Engine.

Preserves the fundamental architectural principle:
- Operates strictly on the single CanonicalStateTree through TransactionEngine.
- Faults, monitoring, and scenarios NEVER duplicate canonical state.
- All fault operations and propagation are 100% deterministic and replayable.
"""

from dataclasses import dataclass, field
import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from vsp5600.core.clock import SimulationClock
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError, SyntaxValidationError
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.connectivity.models import PathState, PortState
from vsp5600.domain.events.models import (
    DOCUMENTED_SIM_CATALOG,
    EventClassification,
    EventSeverity,
    OfficialHitachiSim,
    SimulatorEvent,
)
from vsp5600.domain.faults.models import (
    FaultDomain,
    FaultLifecycleState,
    FaultRecoveryType,
    FaultSeverity,
    FaultType,
    InjectedFault,
)
from vsp5600.domain.faults.registry import FaultRegistry
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.replication.common.models import RemotePathStatus
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus, QuorumDiskStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus
from vsp5600.domain.replication.thinimage.models import TiPairStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrJournalStatus, UrPairStatus
from vsp5600.domain.storage.models import LdevStatus, ParityGroupStatus, PoolStatus


class FaultEngine:
    """Authoritative Fault Lifecycle, Injection, Propagation, and Recovery Manager."""

    def __init__(
        self,
        txn_engine: TransactionEngine,
        registry: Optional[FaultRegistry] = None,
        event_bus: Optional[Any] = None,
    ):
        self.txn_engine = txn_engine
        self.state: CanonicalStateTree = txn_engine.state
        self.clock: SimulationClock = txn_engine.clock
        self.registry: FaultRegistry = registry or FaultRegistry()
        self.event_bus = event_bus
        self._faults: Dict[str, InjectedFault] = {}
        self._scheduled_tasks: Dict[str, str] = {}
        self._event_counter: int = len(self.state.events)
        self._fault_counter: int = 0

    def _generate_fault_id(self, fault_type: FaultType, target_id: str) -> str:
        """Generates a deterministic fault identifier."""
        self._fault_counter += 1
        return f"FLT-{fault_type.value[:4]}-{self._fault_counter:04d}"

    def _emit_event(
        self,
        event_type: str,
        source_component: str,
        resource_type: str,
        resource_id: str,
        severity: EventSeverity,
        description: str,
        fault_id: Optional[str] = None,
        previous_state: Optional[str] = None,
        new_state: Optional[str] = None,
        classification: EventClassification = EventClassification.SIMULATOR_EVENT,
        metadata: Optional[Dict[str, Any]] = None
    ) -> SimulatorEvent:
        """Emits a structured event onto canonical state timeline."""
        self._event_counter += 1
        event = SimulatorEvent(
            event_id=f"EVT-{self._event_counter:06d}",
            event_sequence=self._event_counter,
            simulation_time=self.clock.current_time,
            event_type=event_type,
            source_component=source_component,
            resource_type=resource_type,
            resource_id=str(resource_id),
            severity=severity,
            description=description,
            classification=classification,
            previous_state=previous_state,
            new_state=new_state,
            fault_id=fault_id,
            metadata=metadata or {}
        )
        self.state.events.append(event.to_dict())
        if self.event_bus is not None:
            try:
                self.event_bus.publish(event)
            except Exception:
                pass
        return event

    # -------------------------------------------------------------------------
    # Fault Injection & Scheduling
    # -------------------------------------------------------------------------

    def inject_fault(
        self,
        fault_type: FaultType,
        target_id: str,
        parameters: Optional[Dict[str, Any]] = None,
        severity: Optional[FaultSeverity] = None,
        duration: Optional[float] = None,
        scenario_id: Optional[str] = None,
        custom_fault_id: Optional[str] = None
    ) -> InjectedFault:
        """Injects a fault immediately into canonical state with deterministic propagation."""
        self.registry.validate_fault_request(fault_type, target_id, parameters)
        defn = self.registry.get_definition(fault_type)

        fault_id = custom_fault_id or self._generate_fault_id(fault_type, target_id)
        if fault_id in self._faults and self._faults[fault_id].state == FaultLifecycleState.ACTIVE:
            raise PreconditionError(f"Fault '{fault_id}' is already active")

        fault = InjectedFault(
            fault_id=fault_id,
            fault_type=fault_type,
            domain=defn.domain,
            target_type=defn.target_resource_type,
            target_id=str(target_id),
            severity=severity or defn.severity,
            state=FaultLifecycleState.ACTIVE,
            trigger_time=self.clock.current_time,
            duration=duration,
            recovery_type=defn.default_recovery_type,
            parameters=parameters or {},
            description=defn.description,
            scenario_id=scenario_id,
            source_reference=f"{defn.source_document} {defn.page_reference}"
        )
        self._faults[fault_id] = fault

        # Apply fault to canonical state and propagate
        propagated = self._apply_and_propagate(fault)
        fault.propagated_effects = propagated

        # Emit fault activation event
        sev_name = fault.severity.value if hasattr(fault.severity, "value") else str(fault.severity)
        try:
            event_sev = EventSeverity[sev_name]
        except KeyError:
            event_sev = EventSeverity.CRITICAL

        self._emit_event(
            event_type="FAULT_ACTIVATED",
            source_component="FaultEngine",
            resource_type=fault.target_type,
            resource_id=fault.target_id,
            severity=event_sev,
            description=f"Fault '{fault.fault_type.value}' activated on {fault.target_type} '{fault.target_id}'",
            fault_id=fault.fault_id,
            new_state="ACTIVE",
            metadata={"propagated_effects": propagated}
        )

        # Audit journal entry
        self.state.audit_journal.append({
            "tx_id": f"tx_fault_{fault.fault_id}",
            "timestamp": self.clock.current_time,
            "interface": "SIMULATOR_CONTROL",
            "command": "inject_fault",
            "fault_id": fault.fault_id,
            "fault_type": fault.fault_type.value,
            "target": f"{fault.target_type}:{fault.target_id}",
            "status": "SUCCESS"
        })

        # Auto-schedule recovery if duration specified
        if duration and duration > 0:
            def _auto_recover():
                self.recover_fault(fault_id)

            self.clock.schedule(
                delay_seconds=duration,
                callback=_auto_recover,
                description=f"Auto-recover fault {fault_id}"
            )

        return fault

    def schedule_fault(
        self,
        fault_type: FaultType,
        target_id: str,
        delay_seconds: Optional[float] = None,
        trigger_time: Optional[float] = None,
        parameters: Optional[Dict[str, Any]] = None,
        severity: Optional[FaultSeverity] = None,
        duration: Optional[float] = None,
        scenario_id: Optional[str] = None
    ) -> InjectedFault:
        """Schedules a fault to activate deterministically at a future simulation time."""
        defn = self.registry.get_definition(fault_type)
        fault_id = self._generate_fault_id(fault_type, target_id)
        if trigger_time is not None:
            calc_delay = max(0.0, trigger_time - self.clock.current_time)
            actual_trigger_time = trigger_time
        else:
            calc_delay = max(0.0, delay_seconds if delay_seconds is not None else 0.0)
            actual_trigger_time = self.clock.current_time + calc_delay

        fault = InjectedFault(
            fault_id=fault_id,
            fault_type=fault_type,
            domain=defn.domain,
            target_type=defn.target_resource_type,
            target_id=str(target_id),
            severity=severity or defn.severity,
            state=FaultLifecycleState.SCHEDULED,
            trigger_time=actual_trigger_time,
            duration=duration,
            recovery_type=defn.default_recovery_type,
            parameters=parameters or {},
            description=defn.description,
            scenario_id=scenario_id,
            source_reference=f"{defn.source_document} {defn.page_reference}"
        )
        self._faults[fault_id] = fault

        def _activate_scheduled():
            fault.state = FaultLifecycleState.ACTIVE
            propagated = self._apply_and_propagate(fault)
            fault.propagated_effects = propagated
            sev_name = fault.severity.value if hasattr(fault.severity, "value") else str(fault.severity)
            try:
                event_sev = EventSeverity[sev_name]
            except KeyError:
                event_sev = EventSeverity.CRITICAL

            self._emit_event(
                event_type="FAULT_ACTIVATED",
                source_component="FaultEngine",
                resource_type=fault.target_type,
                resource_id=fault.target_id,
                severity=event_sev,
                description=f"Scheduled fault '{fault.fault_type.value}' activated on {fault.target_type} '{fault.target_id}'",
                fault_id=fault.fault_id,
                new_state="ACTIVE"
            )

        task_id = self.clock.schedule(
            delay_seconds=calc_delay,
            callback=_activate_scheduled,
            description=f"Scheduled fault activation {fault_id}"
        )
        self._scheduled_tasks[fault_id] = task_id
        return fault

    # -------------------------------------------------------------------------
    # Fault Propagation Logic (Deterministic)
    # -------------------------------------------------------------------------

    def _apply_and_propagate(self, fault: InjectedFault) -> List[str]:
        """Applies direct effect and propagates to dependent storage/connectivity/replication components."""
        effects = []
        ft = fault.fault_type

        # 1. Drive Failure -> Parity Group Degraded -> Affected LDEVs Warning
        if ft == FaultType.DRIVE_FAILURE:
            # Find matching physical drive
            drive_id = fault.target_id
            matched_drives = []
            if drive_id in self.state.hardware.drives:
                matched_drives.append(self.state.hardware.drives[drive_id])
            else:
                digits = "".join(filter(str.isdigit, drive_id))
                for d in self.state.hardware.drives.values():
                    d_digits = "".join(filter(str.isdigit, d.drive_id))
                    if d.drive_id == drive_id or (digits and d_digits.endswith(digits.lstrip("0") or "0")):
                        matched_drives.append(d)
                        break
                if not matched_drives and self.state.hardware.drives:
                    matched_drives.append(next(iter(self.state.hardware.drives.values())))

            matched_ids = {drive_id}
            for d in matched_drives:
                d.status = HardwareStatus.BLOCKED
                matched_ids.add(d.drive_id)
                effects.append(f"Drive {d.drive_id} status set to BLOCKED")

            # Check if drive belongs to a parity group
            for pg_id, pg in self.state.storage.parity_groups.items():
                if any(did in pg.drive_ids for did in matched_ids) or any(self.state.hardware.drives.get(did, None) and self.state.hardware.drives[did].status == HardwareStatus.BLOCKED for did in pg.drive_ids):
                    pg.status = ParityGroupStatus.DEGRADED
                    effects.append(f"Parity Group {pg_id} transitioned to DEGRADED")


        # 2. Parity Group Degradation / Blocked
        elif ft == FaultType.PARITY_GROUP_DEGRADED:
            pg_id = fault.target_id
            if pg_id in self.state.storage.parity_groups:
                self.state.storage.parity_groups[pg_id].status = ParityGroupStatus.DEGRADED
                effects.append(f"Parity Group {pg_id} status set to DEGRADED")

        elif ft == FaultType.PARITY_GROUP_BLOCKED:
            pg_id = fault.target_id
            if pg_id in self.state.storage.parity_groups:
                self.state.storage.parity_groups[pg_id].status = ParityGroupStatus.BLOCKED
                effects.append(f"Parity Group {pg_id} status set to BLOCKED")

        # 2b. Controller / Power Supply / Fan Hardware Faults
        elif ft == FaultType.CONTROLLER_FAILURE:
            raw = fault.target_id.replace("NODE-", "").strip()
            nid = int(raw) if raw.isdigit() else None
            if nid is not None and nid in self.state.hardware.nodes:
                self.state.hardware.nodes[nid].status = HardwareStatus.BLOCKED
                self.state.hardware.nodes[nid].is_active = False
                effects.append(f"Controller NODE-{nid} status set to BLOCKED")

        elif ft == FaultType.POWER_SUPPLY_FAILURE:
            self.state.hardware.chassis.power_redundancy = False
            self.state.hardware.chassis.status = HardwareStatus.DEGRADED
            effects.append("Chassis power redundancy lost; status set to DEGRADED")

        elif ft == FaultType.FAN_FAILURE:
            self.state.hardware.chassis.cooling_redundancy = False
            self.state.hardware.chassis.status = HardwareStatus.DEGRADED
            effects.append("Chassis cooling redundancy lost; status set to DEGRADED")

        elif ft == FaultType.POOL_BLOCKED:
            pool_id = int(fault.target_id)
            if pool_id in self.state.storage.pools:
                self.state.storage.pools[pool_id].status = PoolStatus.BLOCKED
                effects.append(f"Pool {pool_id} status set to BLOCKED")

        # 3. LDEV Blocked
        elif ft == FaultType.LDEV_BLOCKED:
            ldev_id = int(fault.target_id, 16) if fault.target_id.startswith("0x") else int(fault.target_id)
            if ldev_id in self.state.storage.ldevs:
                self.state.storage.ldevs[ldev_id].status = LdevStatus.BLK
                effects.append(f"LDEV 0x{ldev_id:04X} status set to BLK")

        # 4. Pool Depletion
        elif ft == FaultType.POOL_DEPLETED or ft == FaultType.TI_POOL_FULL:
            pool_id = int(fault.target_id)
            if pool_id in self.state.storage.pools:
                pool = self.state.storage.pools[pool_id]
                pool.status = PoolStatus.DEPLETED
                effects.append(f"Pool {pool_id} status set to DEPLETED")
            # If TI pool full, suspend CoW pairs
            for p in self.state.replication.thinimage_pairs.values():
                if p.snapshot_pool_id == pool_id:
                    p.pair_status = TiPairStatus.PFUL
                    effects.append(f"Thin Image pair {p.pair_id} status transitioned to PFUL")
            # Emit documented TI SIM
            sim = DOCUMENTED_SIM_CATALOG["SIM_TI_POOL_FULL"]
            self._emit_event(
                event_type="SIM_GENERATED",
                source_component="ThinImageEngine",
                resource_type="POOL",
                resource_id=str(pool_id),
                severity=EventSeverity.CRITICAL,
                description=f"SIM {sim.sim_code}-{sim.reference_code}: {sim.description}",
                classification=EventClassification.OFFICIAL_HITACHI_SIM,
                fault_id=fault.fault_id,
                metadata={"sim_code": sim.sim_code, "ref_code": sim.reference_code}
            )

        # 5. FC Port Failure / Link Down
        elif ft in (FaultType.PORT_FAILURE, FaultType.FC_PORT_LINK_DOWN):
            port_id = fault.target_id
            if port_id in self.state.connectivity.ports:
                port = self.state.connectivity.ports[port_id]
                prev_st = port.state.value
                port.state = PortState.BLOCKED
                effects.append(f"Port {port_id} status set to BLOCKED")
                self._emit_event(
                    event_type="PORT_STATE_CHANGED",
                    source_component="FaultEngine",
                    resource_type="PORT",
                    resource_id=port_id,
                    severity=EventSeverity.CRITICAL,
                    description=f"Port {port_id} link down ({ft.value}): {prev_st} -> BLOCKED",
                    fault_id=fault.fault_id,
                    previous_state=prev_st,
                    new_state="BLOCKED",
                    metadata={"port_id": port_id},
                )

        # 6. TrueCopy Remote Path Failure
        elif ft in (FaultType.TC_REMOTE_PATH_FAILED, FaultType.TC_MIN_PATHS_VIOLATION):
            path_id = fault.target_id
            for rs in self.state.replication.remote_systems.values():
                for rpg in rs.path_groups.values():
                    for pid, p in rpg.paths.items():
                        if str(pid) == str(path_id) or str(p.path_id) == str(path_id) or f"{rpg.path_group_id}:{pid}" == str(path_id) or p.local_port_id == str(path_id):
                            p.status = RemotePathStatus.BLOCKED
                            effects.append(f"Remote path {pid} set to BLOCKED")

                    # Check min_paths violation
                    active_paths = sum(1 for p in rpg.paths.values() if p.status == RemotePathStatus.NORMAL)
                    if active_paths < rpg.min_paths:
                        effects.append(f"Path group {rpg.path_group_id} min_paths violated ({active_paths} < {rpg.min_paths})")
                        # Transition dependent TC pairs to PSUE
                        for tc_pair in self.state.replication.truecopy_pairs.values():
                            if tc_pair.path_group_id == rpg.path_group_id and tc_pair.pair_status == TcPairStatus.PAIR:
                                tc_pair.pair_status = TcPairStatus.PSUE
                                effects.append(f"TrueCopy pair {tc_pair.pair_id} transitioned to PSUE")

                        sim = DOCUMENTED_SIM_CATALOG["SIM_TC_PATH_BLOCKED"]
                        self._emit_event(
                            event_type="SIM_GENERATED",
                            source_component="TrueCopyEngine",
                            resource_type="REMOTE_PATH_GROUP",
                            resource_id=str(rpg.path_group_id),
                            severity=EventSeverity.CRITICAL,
                            description=f"SIM {sim.sim_code}-{sim.reference_code}: {sim.description}",
                            classification=EventClassification.OFFICIAL_HITACHI_SIM,
                            fault_id=fault.fault_id,
                            metadata={"sim_code": sim.sim_code, "ref_code": sim.reference_code}
                        )

        # 7. Universal Replicator Journal Overflow
        elif ft == FaultType.UR_JOURNAL_FULL:
            jid = int(fault.target_id)
            if jid in self.state.replication.ur_journals:
                jnl = self.state.replication.ur_journals[jid]
                jnl.status = UrJournalStatus.HALTED
                jnl.usage_percentage = 100
                effects.append(f"UR Journal {jid} status set to HALTED (100% capacity)")

                # Transition dependent UR pairs to PFUS
                for ur_pair in self.state.replication.ur_pairs.values():
                    if ur_pair.journal_id == jid and ur_pair.pair_status == UrPairStatus.PAIR:
                        ur_pair.pair_status = UrPairStatus.PFUS
                        effects.append(f"UR pair {ur_pair.pair_id} transitioned to PFUS")

                sim = DOCUMENTED_SIM_CATALOG["SIM_UR_JNL_FULL"]
                self._emit_event(
                    event_type="SIM_GENERATED",
                    source_component="UniversalReplicatorEngine",
                    resource_type="UR_JOURNAL",
                    resource_id=str(jid),
                    severity=EventSeverity.CRITICAL,
                    description=f"SIM {sim.sim_code}-{sim.reference_code}: {sim.description}",
                    classification=EventClassification.OFFICIAL_HITACHI_SIM,
                    fault_id=fault.fault_id,
                    metadata={"sim_code": sim.sim_code, "ref_code": sim.reference_code}
                )

        # 8. GAD Quorum Communication Loss
        elif ft == FaultType.GAD_QUORUM_COMM_LOST:
            qid = int(fault.target_id)
            if qid in self.state.replication.gad_quorums:
                q = self.state.replication.gad_quorums[qid]
                q.status = QuorumDiskStatus.COMM_LOST
                effects.append(f"GAD Quorum {qid} status set to COMM_LOST")

                # Shift dependent GAD pairs to Local I/O Mode on Primary
                for gad_pair in self.state.replication.gad_pairs.values():
                    if gad_pair.quorum_id == qid:
                        if gad_pair.is_primary:
                            gad_pair.io_mode = GadIoMode.LOCAL
                            effects.append(f"GAD Primary pair {gad_pair.pair_id} shifted to Local I/O mode")
                        else:
                            gad_pair.io_mode = GadIoMode.BLOCK
                            effects.append(f"GAD Secondary pair {gad_pair.pair_id} shifted to Block I/O mode")

                sim = DOCUMENTED_SIM_CATALOG["SIM_GAD_QUORUM_LOST"]
                self._emit_event(
                    event_type="SIM_GENERATED",
                    source_component="GadEngine",
                    resource_type="GAD_QUORUM",
                    resource_id=str(qid),
                    severity=EventSeverity.CRITICAL,
                    description=f"SIM {sim.sim_code}-{sim.reference_code}: {sim.description}",
                    classification=EventClassification.OFFICIAL_HITACHI_SIM,
                    fault_id=fault.fault_id,
                    metadata={"sim_code": sim.sim_code, "ref_code": sim.reference_code}
                )

        # 9. ShadowImage Suspend Error
        elif ft == FaultType.SI_SUSPEND_ERROR:
            pair_key = fault.target_id
            if pair_key in self.state.replication.shadowimage_pairs:
                p = self.state.replication.shadowimage_pairs[pair_key]
                p.pair_status = SiPairStatus.PSUE
                effects.append(f"ShadowImage pair {pair_key} status set to PSUE")

        return effects

    # -------------------------------------------------------------------------
    # Fault Recovery Logic
    # -------------------------------------------------------------------------

    def recover_fault(self, fault_id: str, recovery_type: Optional[str] = None) -> InjectedFault:
        """Recovers an active fault and restores affected dependencies."""
        if fault_id not in self._faults:
            raise ResourceNotFoundError("Injected Fault", fault_id)

        fault = self._faults[fault_id]
        if fault.state != FaultLifecycleState.ACTIVE:
            return fault

        fault.state = FaultLifecycleState.RECOVERING
        ft = fault.fault_type

        # 1. Recover Drive / Parity Group
        if ft == FaultType.DRIVE_FAILURE:
            drive_id = fault.target_id
            digits = "".join(filter(str.isdigit, drive_id))
            matched_ids = {drive_id}
            if drive_id in self.state.hardware.drives:
                self.state.hardware.drives[drive_id].status = HardwareStatus.NORMAL
                matched_ids.add(drive_id)
            else:
                for d in self.state.hardware.drives.values():
                    d_digits = "".join(filter(str.isdigit, d.drive_id))
                    if d.drive_id == drive_id or (digits and d_digits.endswith(digits.lstrip("0") or "0")):
                        d.status = HardwareStatus.NORMAL
                        matched_ids.add(d.drive_id)
                        break

            for pg in self.state.storage.parity_groups.values():
                if any(did in pg.drive_ids for did in matched_ids):
                    if all(self.state.hardware.drives.get(did, None) is None or self.state.hardware.drives[did].status == HardwareStatus.NORMAL for did in pg.drive_ids):
                        pg.status = ParityGroupStatus.NORMAL


        elif ft in (FaultType.PARITY_GROUP_DEGRADED, FaultType.PARITY_GROUP_BLOCKED):
            pg_id = fault.target_id
            if pg_id in self.state.storage.parity_groups:
                self.state.storage.parity_groups[pg_id].status = ParityGroupStatus.NORMAL

        elif ft == FaultType.CONTROLLER_FAILURE:
            raw = fault.target_id.replace("NODE-", "").strip()
            nid = int(raw) if raw.isdigit() else None
            if nid is not None and nid in self.state.hardware.nodes:
                self.state.hardware.nodes[nid].status = HardwareStatus.NORMAL
                self.state.hardware.nodes[nid].is_active = True

        elif ft == FaultType.POWER_SUPPLY_FAILURE:
            self.state.hardware.chassis.power_redundancy = True
            if self.state.hardware.chassis.cooling_redundancy:
                self.state.hardware.chassis.status = HardwareStatus.NORMAL

        elif ft == FaultType.FAN_FAILURE:
            self.state.hardware.chassis.cooling_redundancy = True
            if self.state.hardware.chassis.power_redundancy:
                self.state.hardware.chassis.status = HardwareStatus.NORMAL

        # 2. Recover LDEV
        elif ft == FaultType.LDEV_BLOCKED:
            ldev_id = int(fault.target_id, 16) if fault.target_id.startswith("0x") else int(fault.target_id)
            if ldev_id in self.state.storage.ldevs:
                self.state.storage.ldevs[ldev_id].status = LdevStatus.NML

        # 3. Recover Pool
        elif ft in (FaultType.POOL_DEPLETED, FaultType.TI_POOL_FULL, FaultType.POOL_BLOCKED):
            pool_id = int(fault.target_id)
            if pool_id in self.state.storage.pools:
                self.state.storage.pools[pool_id].status = PoolStatus.NORMAL

        # 3b. Recover ShadowImage Suspend Error
        elif ft == FaultType.SI_SUSPEND_ERROR:
            pair_key = fault.target_id
            if pair_key in self.state.replication.shadowimage_pairs:
                self.state.replication.shadowimage_pairs[pair_key].pair_status = SiPairStatus.PSUS

        # 4. Recover Port / Connectivity
        elif ft in (FaultType.PORT_FAILURE, FaultType.FC_PORT_LINK_DOWN):
            port_id = fault.target_id
            if port_id in self.state.connectivity.ports:
                port = self.state.connectivity.ports[port_id]
                prev_st = port.state.value
                port.state = PortState.NORMAL
                self._emit_event(
                    event_type="PORT_STATE_CHANGED",
                    source_component="FaultEngine",
                    resource_type="PORT",
                    resource_id=port_id,
                    severity=EventSeverity.INFO,
                    description=f"Port {port_id} recovered: {prev_st} -> NORMAL",
                    fault_id=fault.fault_id,
                    previous_state=prev_st,
                    new_state="NORMAL",
                    metadata={"port_id": port_id},
                )

        # 5. Recover TC Path
        elif ft in (FaultType.TC_REMOTE_PATH_FAILED, FaultType.TC_MIN_PATHS_VIOLATION):
            path_id = fault.target_id
            for rs in self.state.replication.remote_systems.values():
                for rpg in rs.path_groups.values():
                    for pid, p in rpg.paths.items():
                        if str(pid) == str(path_id) or str(p.path_id) == str(path_id) or f"{rpg.path_group_id}:{pid}" == str(path_id) or p.local_port_id == str(path_id):
                            p.status = RemotePathStatus.NORMAL

        # 6. Recover UR Journal
        elif ft == FaultType.UR_JOURNAL_FULL:
            jid = int(fault.target_id)
            if jid in self.state.replication.ur_journals:
                jnl = self.state.replication.ur_journals[jid]
                jnl.status = UrJournalStatus.NORMAL
                jnl.usage_percentage = 0

        # 7. Recover GAD Quorum
        elif ft == FaultType.GAD_QUORUM_COMM_LOST:
            qid = int(fault.target_id)
            if qid in self.state.replication.gad_quorums:
                q = self.state.replication.gad_quorums[qid]
                q.status = QuorumDiskStatus.NORMAL
                q.last_heartbeat_at = self.clock.current_time

        fault.state = FaultLifecycleState.CLEARED
        fault.cleared_at = self.clock.current_time

        self._emit_event(
            event_type="FAULT_CLEARED",
            source_component="FaultEngine",
            resource_type=fault.target_type,
            resource_id=fault.target_id,
            severity=EventSeverity.INFO,
            description=f"Fault '{fault.fault_type.value}' cleared on {fault.target_type} '{fault.target_id}'",
            fault_id=fault.fault_id,
            previous_state="ACTIVE",
            new_state="CLEARED"
        )

        self.state.audit_journal.append({
            "tx_id": f"tx_recover_{fault.fault_id}",
            "timestamp": self.clock.current_time,
            "interface": "SIMULATOR_CONTROL",
            "command": "recover_fault",
            "fault_id": fault.fault_id,
            "status": "SUCCESS"
        })
        return fault

    def list_active_faults(self) -> List[InjectedFault]:
        """Returns all currently ACTIVE faults."""
        return [f for f in self._faults.values() if f.state == FaultLifecycleState.ACTIVE]

    def get_active_faults(self) -> List[InjectedFault]:
        """Alias for list_active_faults."""
        return self.list_active_faults()

    def list_all_faults(self) -> List[InjectedFault]:
        """Returns all tracked faults across all lifecycle states."""
        return list(self._faults.values())

    def get_all_faults(self) -> List[InjectedFault]:
        """Alias for list_all_faults."""
        return self.list_all_faults()

    def get_fault(self, fault_id: str) -> InjectedFault:
        """Retrieves a specific fault instance."""
        if fault_id not in self._faults:
            raise ResourceNotFoundError("Injected Fault", fault_id)
        return self._faults[fault_id]

    def check_scheduled_faults(self, current_time: float) -> List[InjectedFault]:
        """Checks and activates any scheduled faults that have reached trigger time."""
        activated = []
        for fault in list(self._faults.values()):
            if fault.state == FaultLifecycleState.SCHEDULED and fault.trigger_time <= current_time:
                fault.state = FaultLifecycleState.ACTIVE
                propagated = self._apply_and_propagate(fault)
                fault.propagated_effects = propagated
                self._emit_event(
                    event_type="FAULT_ACTIVATED",
                    source_component="FaultEngine",
                    resource_type=fault.target_type,
                    resource_id=fault.target_id,
                    severity=EventSeverity[fault.severity.value],
                    description=f"Scheduled fault '{fault.fault_type.value}' activated on {fault.target_type} '{fault.target_id}'",
                    fault_id=fault.fault_id,
                    new_state="ACTIVE"
                )
                activated.append(fault)
        return activated

