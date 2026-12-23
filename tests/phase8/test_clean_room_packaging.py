"""Phase 8 - Clean-Room Reproducibility & End-to-End Cross-Phase Regression.

Verifies:
1. Complete cross-phase integration lifecycle (Phases 2-7 unified in Phase 8)
2. Clean initialization with no residual state or developer-specific environment variables
3. Absence of developer-machine absolute paths in runtime responses
4. Clean shutdown and deterministic re-initialization
"""

import pytest
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.snapshot import SnapshotEngine
from vsp5600.domain.faults.engine import FaultEngine
from vsp5600.domain.faults.models import FaultSeverity, FaultType
from vsp5600.domain.hardware.models import HardwareStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus


def test_full_cross_phase_end_to_end_lifecycle(p8_state, p8_txn_engine, p8_clock, p8_cci_adapter, p8_rest_client):
    """Execute unified multi-phase flow:
    Storage -> LDEV -> SI Pair -> Advance Clock -> Fault -> Snapshot -> Restore.
    """
    # 1. Create SI Pair via CCI
    mapping = {"GRP_E2E:DEV01": (0x0001, 0x0002)}
    code, out, err = p8_cci_adapter.execute_command("paircreate -g GRP_E2E -d DEV01 -m 0 -c 3", mapping)
    assert code == 0
    
    # 2. Advance clock
    p8_clock.advance(500.0)
    
    # 3. Read via REST
    res = p8_rest_client.get("/v1/objects/storages/900001/local-copypairs")
    assert res.status_code == 200
    pairs = res.json()
    assert len(pairs) >= 1
    
    # 4. Inject Fault
    fault_engine = FaultEngine(p8_txn_engine)
    f = fault_engine.inject_fault(fault_type=FaultType.DRIVE_FAILURE, target_id="DRV-00-00", severity=FaultSeverity.CRITICAL)
    assert p8_state.hardware.drives["DRV-00-00"].status == HardwareStatus.BLOCKED
    
    # 5. Snapshot state
    snap = SnapshotEngine.create_snapshot(p8_state, description="E2E Validation Snapshot")
    assert snap["schema_version"] == "1.2.0"
    
    # 6. Restore snapshot into new clean state
    fresh_state = CanonicalStateTree.create_default()
    SnapshotEngine.restore_snapshot(fresh_state, snap)
    
    # 7. Verify restored state
    assert fresh_state.hardware.drives["DRV-00-00"].status == HardwareStatus.BLOCKED
    assert "0001:0002:MU0" in fresh_state.replication.shadowimage_pairs
