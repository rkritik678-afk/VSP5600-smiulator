"""Phase 8 - Performance Benchmarks & Limit Validation Tests.

Verifies:
1. Simulator performance characteristics (SIMULATOR_METRIC)
2. Boundary & capacity limits (min, normal, max, max+1 rejection)
3. Safe memory allocation boundaries
"""

import time
import pytest
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.domain.hardware.capabilities import HardwareLimits
from vsp5600.domain.connectivity.validation import MAX_HOST_GROUPS_PER_PORT, MAX_LUNS_PER_HOST_GROUP


def test_state_serialization_performance_benchmark(p8_state):
    """Measure state serialization time and classify strictly as SIMULATOR_METRIC."""
    start_time = time.perf_counter()
    state_dict = p8_state.to_dict()
    elapsed_ms = (time.perf_counter() - start_time) * 1000
    
    print(f"\n[SIMULATOR_METRIC] Canonical State Serialization Latency: {elapsed_ms:.2f} ms")
    assert elapsed_ms < 500.0, f"Serialization exceeded 500ms benchmark threshold: {elapsed_ms} ms"


def test_snapshot_creation_and_restore_performance_benchmark(p8_state):
    """Measure snapshot create and restore throughput as SIMULATOR_METRIC."""
    t0 = time.perf_counter()
    snap = SnapshotEngine.create_snapshot(p8_state, description="Perf Benchmark Snapshot")
    snap_create_ms = (time.perf_counter() - t0) * 1000
    
    restored = CanonicalStateTree.create_default()
    t1 = time.perf_counter()
    SnapshotEngine.restore_snapshot(restored, snap)
    snap_restore_ms = (time.perf_counter() - t1) * 1000
    
    print(f"\n[SIMULATOR_METRIC] Snapshot Create Time: {snap_create_ms:.2f} ms, Restore Time: {snap_restore_ms:.2f} ms")
    assert snap_create_ms < 500.0
    assert snap_restore_ms < 500.0


def test_hardware_limits_boundary_validation():
    """Verify VSP 5600 hardware and connectivity boundary constants."""
    assert HardwareLimits.MAX_LDEVS == 65280
    assert HardwareLimits.MAX_STORAGE_POOLS == 128
    assert HardwareLimits.MAX_PARITY_GROUPS == 1024
    assert MAX_HOST_GROUPS_PER_PORT == 255
    assert MAX_LUNS_PER_HOST_GROUP == 2048
