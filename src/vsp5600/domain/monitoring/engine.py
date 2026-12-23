"""Monitoring Engine, Alert Processing, Threshold Evaluation, and Event Correlation.

Authoritative principle:
- Monitoring is a deterministic, rebuildable read model.
- No background polling threads; deterministic evaluation on demand or clock step.
"""

from typing import Any, Dict, List, Optional, Set, Tuple

from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.connectivity.models import PathState, PortState
from vsp5600.domain.events.models import EventSeverity, SimulatorEvent
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.monitoring.models import (
    Alert,
    AlertSeverity,
    ComponentHealthSummary,
    HealthStatus,
    OperationalHealthReport,
)
from vsp5600.domain.replication.common.models import RemotePathStatus
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus, QuorumDiskStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus
from vsp5600.domain.replication.thinimage.models import TiPairStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus
from vsp5600.domain.replication.universal_replicator.models import UrJournalStatus, UrPairStatus
from vsp5600.domain.storage.models import LdevStatus, ParityGroupStatus, PoolStatus


class MonitoringEngine:
    """Evaluates array status across all 5 domains and compiles the operational read model."""

    def __init__(self, state: CanonicalStateTree, fault_engine: Optional[Any] = None, event_bus: Optional[Any] = None):
        self.state = state
        self.fault_engine = fault_engine
        self.event_bus = event_bus
        self._alerts: Dict[str, Alert] = {}
        self._alert_counter: int = 0

    def create_alert(
        self,
        alert_type: str,
        severity: AlertSeverity,
        resource_type: str,
        resource_id: str,
        message: str,
        current_time: float,
        source_sim_code: Optional[str] = None
    ) -> Alert:
        """Creates a tracked alert instance."""
        self._alert_counter += 1
        alert_id = f"ALT-{self._alert_counter:04d}"
        alert = Alert(
            alert_id=alert_id,
            alert_type=alert_type,
            severity=severity,
            resource_type=resource_type,
            resource_id=str(resource_id),
            message=message,
            triggered_at=current_time,
            source_sim_code=source_sim_code
        )
        self._alerts[alert_id] = alert
        return alert

    def clear_alert(self, alert_id: str, current_time: float) -> Optional[Alert]:
        """Clears an active alert."""
        if alert_id in self._alerts:
            alert = self._alerts[alert_id]
            alert.is_active = False
            alert.cleared_at = current_time
            return alert
        return None

    def _derive_state_alerts(self, current_time: float) -> List[Alert]:
        """Deterministically derives active alerts directly from unhealthy canonical state."""
        derived: List[Alert] = []
        hw_ch = self.state.hardware.chassis
        if hw_ch.status != HardwareStatus.NORMAL:
            derived.append(Alert(
                alert_id=f"DER-CH-{hw_ch.chassis_id}",
                alert_type="CHASSIS_FAULT",
                severity=AlertSeverity.WARNING if hw_ch.status == HardwareStatus.DEGRADED else AlertSeverity.CRITICAL,
                resource_type="CHASSIS",
                resource_id=hw_ch.chassis_id,
                message=f"Chassis {hw_ch.chassis_id} is in status {hw_ch.status.value} (power_redundancy={hw_ch.power_redundancy}, cooling_redundancy={hw_ch.cooling_redundancy})",
                triggered_at=current_time,
                source_sim_code="SIM-218000",
            ))
        for node in self.state.hardware.nodes.values():
            if node.status != HardwareStatus.NORMAL:
                derived.append(Alert(
                    alert_id=f"DER-NODE-{node.node_id}",
                    alert_type="CONTROLLER_FAULT",
                    severity=AlertSeverity.CRITICAL if node.status in (HardwareStatus.BLOCKED, HardwareStatus.UNINSTALLED) else AlertSeverity.WARNING,
                    resource_type="CONTROLLER_NODE",
                    resource_id=f"NODE-{node.node_id}",
                    message=f"Controller node NODE-{node.node_id} is in status {node.status.value}",
                    triggered_at=current_time,
                    source_sim_code="SIM-218100",
                ))
        for d in self.state.hardware.drives.values():
            if d.status != HardwareStatus.NORMAL:
                derived.append(Alert(
                    alert_id=f"DER-DRV-{d.drive_id}",
                    alert_type="DRIVE_FAULT",
                    severity=AlertSeverity.CRITICAL if d.status in (HardwareStatus.BLOCKED, HardwareStatus.UNINSTALLED) else AlertSeverity.WARNING,
                    resource_type="DRIVE",
                    resource_id=d.drive_id,
                    message=f"Physical drive {d.drive_id} is in status {d.status.value}",
                    triggered_at=current_time,
                    source_sim_code="SIM-220000",
                ))
        for pg in self.state.storage.parity_groups.values():
            if pg.status != ParityGroupStatus.NORMAL:
                derived.append(Alert(
                    alert_id=f"DER-PG-{pg.pg_id}",
                    alert_type="PARITY_GROUP_ALERT",
                    severity=AlertSeverity.CRITICAL if pg.status == ParityGroupStatus.BLOCKED else AlertSeverity.WARNING,
                    resource_type="PARITY_GROUP",
                    resource_id=pg.pg_id,
                    message=f"Parity Group {pg.pg_id} is {pg.status.value}",
                    triggered_at=current_time,
                ))
        for pool in self.state.storage.pools.values():
            if pool.status in (PoolStatus.WARNING, PoolStatus.DEPLETED, PoolStatus.BLOCKED):
                derived.append(Alert(
                    alert_id=f"DER-POOL-{pool.pool_id}",
                    alert_type="POOL_CAPACITY_ALERT",
                    severity=AlertSeverity.WARNING if pool.status == PoolStatus.WARNING else AlertSeverity.CRITICAL,
                    resource_type="POOL",
                    resource_id=str(pool.pool_id),
                    message=f"Pool {pool.pool_id} ({pool.pool_name}) is {pool.status.value}",
                    triggered_at=current_time,
                    source_sim_code="SIM-625000" if pool.status == PoolStatus.DEPLETED else "SIM-623000",
                ))
        for ldev in self.state.storage.ldevs.values():
            if ldev.status == LdevStatus.BLK:
                derived.append(Alert(
                    alert_id=f"DER-LDEV-{ldev.ldev_id:04X}",
                    alert_type="LDEV_BLOCKED",
                    severity=AlertSeverity.CRITICAL,
                    resource_type="LDEV",
                    resource_id=f"0x{ldev.ldev_id:04X}",
                    message=f"LDEV 0x{ldev.ldev_id:04X} ({ldev.name}) is BLOCKED (BLK)",
                    triggered_at=current_time,
                ))
        for port in self.state.connectivity.ports.values():
            if port.state in (PortState.BLOCKED, PortState.FAILED):
                derived.append(Alert(
                    alert_id=f"DER-PORT-{port.port_id}",
                    alert_type="PORT_DOWN",
                    severity=AlertSeverity.CRITICAL,
                    resource_type="PORT",
                    resource_id=port.port_id,
                    message=f"Front-end port {port.port_id} is {port.state.value}",
                    triggered_at=current_time,
                ))
        for p in self.state.replication.shadowimage_pairs.values():
            if p.pair_status == SiPairStatus.PSUE:
                derived.append(Alert(
                    alert_id=f"DER-SI-{p.pair_id}", alert_type="SI_PSUE", severity=AlertSeverity.CRITICAL,
                    resource_type="SI_PAIR", resource_id=p.pair_id,
                    message=f"ShadowImage pair {p.pair_id} is in PSUE error status", triggered_at=current_time,
                ))
        for p in self.state.replication.thinimage_pairs.values():
            if p.pair_status in (TiPairStatus.PFUL, TiPairStatus.PFUS, TiPairStatus.PSUE):
                derived.append(Alert(
                    alert_id=f"DER-TI-{p.pair_id}", alert_type="TI_ERROR", severity=AlertSeverity.CRITICAL,
                    resource_type="TI_PAIR", resource_id=p.pair_id,
                    message=f"Thin Image snapshot {p.pair_id} is in {p.pair_status.value}", triggered_at=current_time,
                    source_sim_code="SIM-625000",
                ))
        for p in self.state.replication.truecopy_pairs.values():
            if p.pair_status == TcPairStatus.PSUE:
                derived.append(Alert(
                    alert_id=f"DER-TC-{p.pair_id}", alert_type="TC_PSUE", severity=AlertSeverity.CRITICAL,
                    resource_type="TC_PAIR", resource_id=p.pair_id,
                    message=f"TrueCopy pair {p.pair_id} is in PSUE error status", triggered_at=current_time,
                ))
        for j in self.state.replication.ur_journals.values():
            if j.status in (UrJournalStatus.HALTED, UrJournalStatus.ERROR):
                derived.append(Alert(
                    alert_id=f"DER-JNL-{j.journal_id}", alert_type="UR_JOURNAL_FAULT", severity=AlertSeverity.CRITICAL,
                    resource_type="UR_JOURNAL", resource_id=str(j.journal_id),
                    message=f"UR Journal {j.journal_id} is {j.status.value}", triggered_at=current_time,
                ))
        for p in self.state.replication.ur_pairs.values():
            if p.pair_status in (UrPairStatus.PSUE, UrPairStatus.PFUS):
                derived.append(Alert(
                    alert_id=f"DER-UR-{p.pair_id}", alert_type="UR_ERROR", severity=AlertSeverity.CRITICAL,
                    resource_type="UR_PAIR", resource_id=p.pair_id,
                    message=f"Universal Replicator pair {p.pair_id} is {p.pair_status.value}", triggered_at=current_time,
                ))
        for q in self.state.replication.gad_quorums.values():
            if q.status in (QuorumDiskStatus.COMM_LOST, QuorumDiskStatus.FAILED):
                derived.append(Alert(
                    alert_id=f"DER-QRM-{q.quorum_id}", alert_type="GAD_QUORUM_LOST", severity=AlertSeverity.CRITICAL,
                    resource_type="GAD_QUORUM", resource_id=str(q.quorum_id),
                    message=f"GAD Quorum {q.quorum_id} is {q.status.value}", triggered_at=current_time,
                ))
        for p in self.state.replication.gad_pairs.values():
            if p.pair_status == GadPairStatus.PSUE:
                derived.append(Alert(
                    alert_id=f"DER-GAD-{p.pair_id}", alert_type="GAD_PSUE", severity=AlertSeverity.CRITICAL,
                    resource_type="GAD_PAIR", resource_id=p.pair_id,
                    message=f"GAD pair {p.pair_id} is in PSUE error status", triggered_at=current_time,
                ))
        return derived

    def list_active_alerts(self, current_time: Optional[float] = None) -> List[Alert]:
        """Returns all currently active alerts (manual + derived from live canonical state)."""
        manual = [a for a in self._alerts.values() if a.is_active]
        existing_keys = {(a.resource_type, a.resource_id, a.alert_type) for a in manual}
        ts = current_time if current_time is not None else 0.0
        for d in self._derive_state_alerts(ts):
            if (d.resource_type, d.resource_id, d.alert_type) not in existing_keys:
                manual.append(d)
        return manual

    # -------------------------------------------------------------------------
    # Subsystem Health Evaluation (Deterministic Read-Model)
    # -------------------------------------------------------------------------

    def evaluate_hardware_health(self) -> ComponentHealthSummary:
        """Evaluates hardware subsystem status (controllers, DKUs, physical drives)."""
        drives = list(self.state.hardware.drives.values())
        nodes = list(self.state.hardware.nodes.values())
        boxes = list(self.state.hardware.drive_boxes.values())

        total = len(drives) + len(nodes) + len(boxes)
        healthy = sum(1 for d in drives if d.status == HardwareStatus.NORMAL) + \
                  sum(1 for n in nodes if n.status == HardwareStatus.NORMAL) + \
                  sum(1 for b in boxes if b.status == HardwareStatus.NORMAL)
        failed = (
            sum(1 for d in drives if d.status in (HardwareStatus.BLOCKED, HardwareStatus.UNINSTALLED))
            + sum(1 for n in nodes if n.status in (HardwareStatus.BLOCKED, HardwareStatus.UNINSTALLED))
            + sum(1 for b in boxes if b.status in (HardwareStatus.BLOCKED, HardwareStatus.UNINSTALLED))
        )
        degraded = max(0, total - healthy - failed)

        issues = []
        if self.state.hardware.chassis.status != HardwareStatus.NORMAL:
            issues.append(f"Chassis {self.state.hardware.chassis.chassis_id} is in status {self.state.hardware.chassis.status.value}")
            if self.state.hardware.chassis.status == HardwareStatus.DEGRADED:
                degraded += 1
            else:
                failed += 1
        for n in nodes:
            if n.status != HardwareStatus.NORMAL:
                issues.append(f"Controller node NODE-{n.node_id} is in status {n.status.value}")
        for d in drives:
            if d.status != HardwareStatus.NORMAL:
                issues.append(f"Drive {d.drive_id} is in status {d.status.value}")

        status = HealthStatus.NORMAL
        if failed > 0:
            status = HealthStatus.CRITICAL
        elif degraded > 0:
            status = HealthStatus.DEGRADED

        return ComponentHealthSummary(
            subsystem="HARDWARE",
            status=status,
            total_resources=total,
            healthy_resources=healthy,
            degraded_resources=degraded,
            failed_resources=failed,
            issues=issues
        )


    def evaluate_storage_health(self) -> ComponentHealthSummary:
        """Evaluates storage subsystem status (parity groups, pools, LDEVs)."""
        pgs = list(self.state.storage.parity_groups.values())
        pools = list(self.state.storage.pools.values())
        ldevs = list(self.state.storage.ldevs.values())

        total = len(pgs) + len(pools) + len(ldevs)
        issues = []
        failed_count = 0
        degraded_count = 0

        # Check PGs
        for pg in pgs:
            if pg.status == ParityGroupStatus.DEGRADED:
                degraded_count += 1
                issues.append(f"Parity Group {pg.pg_id} is DEGRADED")
            elif pg.status == ParityGroupStatus.BLOCKED:
                failed_count += 1
                issues.append(f"Parity Group {pg.pg_id} is BLOCKED")

        # Check Pools
        for p in pools:
            if p.status == PoolStatus.DEPLETED:
                failed_count += 1
                issues.append(f"Pool {p.pool_id} is DEPLETED (100% capacity)")
            elif p.status == PoolStatus.WARNING:
                degraded_count += 1
                issues.append(f"Pool {p.pool_id} warning threshold exceeded")

        # Check LDEVs
        for l in ldevs:
            if l.status == LdevStatus.BLK:
                failed_count += 1
                issues.append(f"LDEV 0x{l.ldev_id:04X} is BLOCKED (BLK)")

        healthy_count = total - failed_count - degraded_count
        status = HealthStatus.NORMAL
        if failed_count > 0:
            status = HealthStatus.CRITICAL
        elif degraded_count > 0:
            status = HealthStatus.DEGRADED

        return ComponentHealthSummary(
            subsystem="STORAGE",
            status=status,
            total_resources=total,
            healthy_resources=max(0, healthy_count),
            degraded_resources=degraded_count,
            failed_resources=failed_count,
            issues=issues
        )

    def evaluate_connectivity_health(self) -> ComponentHealthSummary:
        """Evaluates connectivity subsystem status (ports, host groups)."""
        ports = list(self.state.connectivity.ports.values())

        total = len(ports)
        issues = []
        failed_count = 0
        degraded_count = 0

        for port in ports:
            if port.state in (PortState.BLOCKED, PortState.FAILED):
                failed_count += 1
                issues.append(f"Port {port.port_id} is in state {port.state.value}")

        healthy_count = total - failed_count - degraded_count
        status = HealthStatus.NORMAL
        if failed_count > 0:
            status = HealthStatus.CRITICAL
        elif degraded_count > 0:
            status = HealthStatus.DEGRADED

        return ComponentHealthSummary(
            subsystem="CONNECTIVITY",
            status=status,
            total_resources=total,
            healthy_resources=max(0, healthy_count),
            degraded_resources=degraded_count,
            failed_resources=failed_count,
            issues=issues
        )


    def evaluate_replication_health(self) -> ComponentHealthSummary:
        """Evaluates replication subsystem status across all 5 technologies."""
        si_pairs = list(self.state.replication.shadowimage_pairs.values())
        ti_pairs = list(self.state.replication.thinimage_pairs.values())
        tc_pairs = list(self.state.replication.truecopy_pairs.values())
        ur_pairs = list(self.state.replication.ur_pairs.values())
        ur_journals = list(self.state.replication.ur_journals.values())
        gad_pairs = list(self.state.replication.gad_pairs.values())
        gad_quorums = list(self.state.replication.gad_quorums.values())

        total = len(si_pairs) + len(ti_pairs) + len(tc_pairs) + len(ur_pairs) + len(ur_journals) + len(gad_pairs) + len(gad_quorums)
        issues = []
        failed_count = 0
        degraded_count = 0

        # SI check
        for p in si_pairs:
            if p.pair_status == SiPairStatus.PSUE:
                failed_count += 1
                issues.append(f"ShadowImage pair {p.pair_id} is in PSUE error status")

        # TI check
        for p in ti_pairs:
            if p.pair_status in (TiPairStatus.PFUL, TiPairStatus.PFUS, TiPairStatus.PSUE):
                failed_count += 1
                issues.append(f"Thin Image snapshot {p.pair_id} is in {p.pair_status.value} error status")

        # TC check
        for p in tc_pairs:
            if p.pair_status == TcPairStatus.PSUE:
                failed_count += 1
                issues.append(f"TrueCopy pair {p.pair_id} is in PSUE error status")

        # UR check
        for j in ur_journals:
            if j.status in (UrJournalStatus.HALTED, UrJournalStatus.ERROR):
                failed_count += 1
                issues.append(f"UR Journal {j.journal_id} is in {j.status.value} state")

        for p in ur_pairs:
            if p.pair_status in (UrPairStatus.PSUE, UrPairStatus.PFUS):
                failed_count += 1
                issues.append(f"Universal Replicator pair {p.pair_id} is in {p.pair_status.value} state")

        # GAD check
        for q in gad_quorums:
            if q.status in (QuorumDiskStatus.COMM_LOST, QuorumDiskStatus.FAILED):
                failed_count += 1
                issues.append(f"GAD Quorum {q.quorum_id} is in {q.status.value} state")

        for p in gad_pairs:
            if p.pair_status == GadPairStatus.PSUE:
                failed_count += 1
                issues.append(f"GAD pair {p.pair_id} is in PSUE error state")

        healthy_count = total - failed_count - degraded_count
        status = HealthStatus.NORMAL
        if failed_count > 0:
            status = HealthStatus.CRITICAL
        elif degraded_count > 0:
            status = HealthStatus.DEGRADED

        return ComponentHealthSummary(
            subsystem="REPLICATION",
            status=status,
            total_resources=total,
            healthy_resources=max(0, healthy_count),
            degraded_resources=degraded_count,
            failed_resources=failed_count,
            issues=issues
        )

    def generate_health_report(self, current_time: float) -> OperationalHealthReport:
        """Compiles the full operational health read model."""
        hw = self.evaluate_hardware_health()
        st = self.evaluate_storage_health()
        cn = self.evaluate_connectivity_health()
        rp = self.evaluate_replication_health()

        statuses = [hw.status, st.status, cn.status, rp.status]
        overall = HealthStatus.NORMAL
        if HealthStatus.CRITICAL in statuses:
            overall = HealthStatus.CRITICAL
        elif HealthStatus.DEGRADED in statuses:
            overall = HealthStatus.DEGRADED

        active_alerts = self.list_active_alerts(current_time=current_time)
        active_faults_count = (
            len(self.fault_engine.get_active_faults())
            if self.fault_engine is not None and hasattr(self.fault_engine, "get_active_faults")
            else 0
        )

        recent_events_count = len(self.state.events)
        if self.event_bus is not None and hasattr(self.event_bus, "get_events"):
            seen_ids = {str(e.get("event_id", "")) for e in self.state.events if isinstance(e, dict) and e.get("event_id")}
            extra = 0
            for ev in self.event_bus.get_events():
                eid = str(getattr(ev, "event_id", "") or "")
                if not eid or eid not in seen_ids:
                    extra += 1
                    if eid:
                        seen_ids.add(eid)
            recent_events_count += extra

        return OperationalHealthReport(
            system_status=overall,
            simulation_time=current_time,
            hardware=hw,
            storage=st,
            connectivity=cn,
            replication=rp,
            active_faults_count=active_faults_count,
            active_alerts_count=len(active_alerts),
            active_alerts=active_alerts,
            recent_events_count=recent_events_count
        )
