"""Tests for Canonical State Snapshot and Deterministic Restore for Phase 4.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-145).
"""

import pytest

from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.connectivity.models import HostMode, PortState


def test_connectivity_state_snapshot_and_restore(phase4_env):
    """Verifies that connectivity topology and host environment serialize and deserialize with 100% fidelity."""
    txn_engine = phase4_env["txn_engine"]
    state = phase4_env["state"]

    # 1. Mutate connectivity state
    txn_engine.execute_create_host_group(
        port_id="CL1-A",
        host_group_id=2,
        name="Oracle_RAC_Group",
        host_mode="01",  # Solaris
        host_mode_options=[6, 7, 54],
    )
    txn_engine.execute_register_initiator(
        port_id="CL1-A",
        host_group_id=2,
        initiator_id="50:06:0e:80:99:88:77:66",
        nickname="RAC_NODE_01",
    )
    txn_engine.execute_add_lun_mapping(
        port_id="CL1-A",
        host_group_id=2,
        lun_id=10,
        ldev_id=1,
    )
    txn_engine.execute_set_port_state(
        port_id="CL2-B",
        state=PortState.BLOCKED,
    )

    # 2. Take canonical snapshot
    snapshot = state.to_dict()

    # 3. Restore into new canonical state tree
    restored_state = CanonicalStateTree.from_dict(snapshot)

    # 4. Assert full equality of connectivity state
    assert "CL1-A:2" in restored_state.connectivity.host_groups
    hg = restored_state.connectivity.host_groups["CL1-A:2"]
    assert hg.name == "Oracle_RAC_Group"
    assert hg.host_mode == HostMode.MODE_01_SOLARIS
    assert hg.host_mode_options == [6, 7, 54]
    assert "50060E8099887766" in hg.registered_initiators
    assert 10 in hg.lun_mappings
    assert hg.lun_mappings[10].ldev_id == 1

    assert restored_state.connectivity.ports["CL2-B"].state == PortState.BLOCKED

    # 5. Roundtrip snapshot equality
    roundtrip_snapshot = restored_state.to_dict()
    assert snapshot["connectivity"] == roundtrip_snapshot["connectivity"]
    assert snapshot["host"] == roundtrip_snapshot["host"]
