"""RAID Layouts and Capacity Formula Conformance Tests."""

import pytest
from vsp5600.core.errors import PreconditionError
from vsp5600.domain.hardware.capabilities import DOCUMENTED_RAID_LAYOUTS
from vsp5600.domain.storage.capacity import calculate_raid_usable_capacity


def test_raid6_layouts_capacity_calculation():
    """Verifies RAID6 (6D+2P and 14D+2P) usable capacity formulas."""
    drive_cap = 3840000000000  # 3.84 TB

    # 6D+2P (8 drives: 6 data, 2 parity)
    raw, usable = calculate_raid_usable_capacity("RAID6", "6D+2P", drive_cap)
    assert raw == 8 * drive_cap
    assert usable == 6 * drive_cap

    # 14D+2P (16 drives: 14 data, 2 parity)
    raw, usable = calculate_raid_usable_capacity("RAID6", "14D+2P", drive_cap)
    assert raw == 16 * drive_cap
    assert usable == 14 * drive_cap


def test_raid5_layouts_capacity_calculation():
    """Verifies RAID5 (3D+1P and 7D+1P) usable capacity formulas."""
    drive_cap = 3840000000000

    # 3D+1P (4 drives: 3 data, 1 parity)
    raw, usable = calculate_raid_usable_capacity("RAID5", "3D+1P", drive_cap)
    assert raw == 4 * drive_cap
    assert usable == 3 * drive_cap

    # 7D+1P (8 drives: 7 data, 1 parity)
    raw, usable = calculate_raid_usable_capacity("RAID5", "7D+1P", drive_cap)
    assert raw == 8 * drive_cap
    assert usable == 7 * drive_cap


def test_raid1_layouts_capacity_calculation():
    """Verifies RAID1/1+0 (2D+2D and 4D+4D) usable capacity formulas."""
    drive_cap = 3840000000000

    # 2D+2D (4 drives: 2 data, 2 mirror)
    raw, usable = calculate_raid_usable_capacity("RAID1", "2D+2D", drive_cap)
    assert raw == 4 * drive_cap
    assert usable == 2 * drive_cap

    # 4D+4D (8 drives: 4 data, 4 mirror)
    raw, usable = calculate_raid_usable_capacity("RAID1", "4D+4D", drive_cap)
    assert raw == 8 * drive_cap
    assert usable == 4 * drive_cap


def test_undocumented_raid_layout_rejection():
    """Verifies invalid or undocumented RAID layouts are rejected."""
    drive_cap = 3840000000000

    with pytest.raises(PreconditionError):
        calculate_raid_usable_capacity("RAID0", "4D", drive_cap)

    with pytest.raises(PreconditionError):
        calculate_raid_usable_capacity("RAID6", "5D+2P", drive_cap)

    with pytest.raises(PreconditionError):
        calculate_raid_usable_capacity("RAID5", "2D+1P", drive_cap)
