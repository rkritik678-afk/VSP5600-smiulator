"""Tests for Monitoring Engine, Operational Read Models, Alerting, and Rebuildability."""

import pytest

from vsp5600.domain.connectivity.models import PortState
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.monitoring.models import AlertSeverity, HealthStatus
from vsp5600.domain.replication.shadowimage import ShadowImagePair, SiPairStatus
from vsp5600.domain.storage.models import ParityGroupStatus, PoolStatus


def test_monitoring_healthy_baseline(monitoring_engine, txn_engine):
    """Verify healthy array baseline compiles to HealthStatus.NORMAL across all subsystems."""
    report = monitoring_engine.generate_health_report(txn_engine.clock.current_time)

    assert report.system_status == HealthStatus.NORMAL
    assert report.hardware.status == HealthStatus.NORMAL
    assert report.storage.status == HealthStatus.NORMAL
    assert report.connectivity.status == HealthStatus.NORMAL
    assert report.replication.status == HealthStatus.NORMAL
    assert report.active_alerts_count == 0


def test_monitoring_hardware_degradation(monitoring_engine, txn_engine):
    """Verify hardware failure is reflected in read model."""
    txn_engine.state.hardware.drives["DRV-00-00"].status = HardwareStatus.BLOCKED

    report = monitoring_engine.generate_health_report(txn_engine.clock.current_time)
    assert report.system_status == HealthStatus.CRITICAL
    assert report.hardware.status == HealthStatus.CRITICAL
    assert report.hardware.failed_resources >= 1
    assert any("DRV-00-00" in issue for issue in report.hardware.issues)


def test_monitoring_storage_degradation(monitoring_engine, txn_engine):
    """Verify storage health reflects degraded parity group and pool depletion."""
    pg = txn_engine.state.storage.parity_groups["1-1"]
    pg.status = ParityGroupStatus.DEGRADED

    pool = txn_engine.state.storage.pools[0]
    pool.status = PoolStatus.DEPLETED

    report = monitoring_engine.generate_health_report(txn_engine.clock.current_time)
    assert report.system_status == HealthStatus.CRITICAL
    assert report.storage.status == HealthStatus.CRITICAL
    assert report.storage.degraded_resources >= 1
    assert report.storage.failed_resources >= 1


def test_monitoring_replication_error_state(monitoring_engine, txn_engine):
    """Verify replication health reports PSUE error status."""
    si_pair = ShadowImagePair(
        pvol_ldev_id=1,
        svol_ldev_id=2,
        mu_number=0,
        pair_status=SiPairStatus.PSUE,
    )
    txn_engine.state.replication.shadowimage_pairs[si_pair.key] = si_pair

    report = monitoring_engine.generate_health_report(txn_engine.clock.current_time)
    assert report.replication.status == HealthStatus.CRITICAL
    assert report.replication.failed_resources >= 1
    assert any("PSUE" in issue for issue in report.replication.issues)


def test_monitoring_alert_lifecycle(monitoring_engine, txn_engine):
    """Verify alert creation, active query, and clearing."""
    alert = monitoring_engine.create_alert(
        alert_type="TI_POOL_CAPACITY_WARNING",
        severity=AlertSeverity.WARNING,
        resource_type="POOL",
        resource_id="1",
        message="Pool capacity at 85%",
        current_time=txn_engine.clock.current_time,
    )

    assert alert.alert_id.startswith("ALT-")
    assert alert.is_active is True

    active = monitoring_engine.list_active_alerts()
    assert len(active) == 1
    assert active[0].alert_id == alert.alert_id

    # Clear alert
    cleared = monitoring_engine.clear_alert(alert.alert_id, txn_engine.clock.current_time + 10)
    assert cleared.is_active is False
    assert len(monitoring_engine.list_active_alerts()) == 0


def test_monitoring_read_model_rebuildability(monitoring_engine, txn_engine):
    """Verify monitoring read model can be completely discarded and rebuilt identically from canonical state."""
    # Introduce multiple domain states
    txn_engine.state.connectivity.ports["CL1-A"].state = PortState.BLOCKED
    txn_engine.state.storage.parity_groups["1-1"].status = ParityGroupStatus.DEGRADED

    report1 = monitoring_engine.generate_health_report(txn_engine.clock.current_time)

    # Discard monitoring engine cache and create new instance
    from vsp5600.domain.monitoring.engine import MonitoringEngine
    new_monitoring = MonitoringEngine(txn_engine.state)

    report2 = new_monitoring.generate_health_report(txn_engine.clock.current_time)

    # Rebuilt model must be semantically identical
    assert report1.system_status == report2.system_status
    assert report1.hardware.status == report2.hardware.status
    assert report1.storage.status == report2.storage.status
    assert report1.connectivity.status == report2.connectivity.status
    assert report1.replication.status == report2.replication.status
    assert report1.connectivity.failed_resources == report2.connectivity.failed_resources
    assert report1.storage.degraded_resources == report2.storage.degraded_resources
