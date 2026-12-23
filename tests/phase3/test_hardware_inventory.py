"""Hardware Inventory and Topology Tests for VSP 5600 / VSP 5600H."""

import pytest
from vsp5600.domain.hardware.capabilities import HardwareLimits
from vsp5600.domain.hardware.models import (
    ControllerChassis,
    DriveBoxType,
    HardwareStatus,
    HardwareTopology,
    SystemModelType,
)


def test_default_hardware_topology(phase3_env):
    """Verifies default hardware layout creates verified 4-node, 2 NBX box, 48-drive configuration."""
    state = phase3_env["state"]
    hw = state.hardware

    assert hw.chassis.model == "R-DKC"
    assert hw.chassis.cache_capacity_gb == 2048
    assert hw.chassis.shared_memory_gb == 128
    assert hw.chassis.power_redundancy is True
    assert hw.chassis.cooling_redundancy is True

    # 4 Controller Nodes across 2 Node Pairs
    assert len(hw.nodes) == 4
    assert len(hw.node_pairs) == 2
    for pair_id, pair in hw.node_pairs.items():
        assert len(pair.nodes) == 2
        assert pair.status == HardwareStatus.NORMAL

    # 2 NBX Drive Boxes, 24 drives each = 48 NVMe SSDs
    assert len(hw.drive_boxes) == 2
    assert len(hw.drives) == 48

    for box_id, box in hw.drive_boxes.items():
        assert box.box_type == DriveBoxType.NBX
        assert box.max_slots == 24
        assert len(box.installed_drives) == 24


def test_node_pair_scaling_limits():
    """Verifies documented node-pair scaling rules (2 to 8 nodes / 1 to 4 node-pairs)."""
    assert HardwareLimits.MIN_NODES == 2
    assert HardwareLimits.MAX_NODES == 8
    assert HardwareLimits.MIN_NODE_PAIRS == 1
    assert HardwareLimits.MAX_NODE_PAIRS == 4


def test_cache_limits_boundaries():
    """Verifies documented cache and shared memory boundaries."""
    assert HardwareLimits.MIN_CACHE_GB == 256
    assert HardwareLimits.MAX_CACHE_GB == 12288       # 12 TB
    assert HardwareLimits.MIN_SHARED_MEMORY_GB == 64
    assert HardwareLimits.MAX_SHARED_MEMORY_GB == 1024


def test_hardware_status_transitions(phase3_env):
    """Verifies hardware component health status mutations."""
    state = phase3_env["state"]
    node = state.hardware.nodes[0]
    assert node.status == HardwareStatus.NORMAL

    node.status = HardwareStatus.DEGRADED
    assert node.status == HardwareStatus.DEGRADED

    drive = state.hardware.drives["DRV-00-00"]
    drive.status = HardwareStatus.BLOCKED
    assert drive.status == HardwareStatus.BLOCKED
