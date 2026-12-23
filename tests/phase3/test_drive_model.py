"""Physical Drive Model and Enclosure Tests for VSP 5600 / VSP 5600H."""

import pytest
from vsp5600.domain.hardware.capabilities import (
    DRIVE_BOX_CAPACITY,
    MODEL_DRIVE_SUPPORT,
    HardwareLimits,
)
from vsp5600.domain.hardware.models import (
    DriveBoxType,
    DriveFamily,
    HardwareStatus,
    PhysicalDrive,
    SystemModelType,
)


def test_drive_types_and_families():
    """Verifies supported backend drive family classifications."""
    assert DriveFamily.NVME_SSD.value == "NVMe-SSD"
    assert DriveFamily.SAS_SSD.value == "SAS-SSD"
    assert DriveFamily.FMD_DC2.value == "FMD-DC2"
    assert DriveFamily.SAS_HDD_10K.value == "SAS-10K"
    assert DriveFamily.SAS_HDD_7K2.value == "SAS-7.2K"


def test_drive_box_slot_capacities():
    """Verifies documented drive box enclosure slot capacities (MK-98RD9013-10 p. 24)."""
    assert DRIVE_BOX_CAPACITY[DriveBoxType.NBX] == 24   # 2U 24-slot NVMe
    assert DRIVE_BOX_CAPACITY[DriveBoxType.FBX] == 12   # 2U 12-slot FMD
    assert DRIVE_BOX_CAPACITY[DriveBoxType.SBX] == 24   # 2U 24-slot 2.5-inch SAS
    assert DRIVE_BOX_CAPACITY[DriveBoxType.UBX] == 60   # 4U 60-slot 3.5-inch SAS


def test_model_drive_support_matrix():
    """Verifies VSP 5600 All-Flash vs VSP 5600H Hybrid drive family support."""
    vsp5600_support = MODEL_DRIVE_SUPPORT[SystemModelType.VSP_5600]
    assert DriveFamily.NVME_SSD in vsp5600_support
    assert DriveFamily.SAS_SSD in vsp5600_support
    assert DriveFamily.FMD_DC2 in vsp5600_support
    assert DriveFamily.SAS_HDD_10K not in vsp5600_support  # VSP 5600 is All-Flash

    vsp5600h_support = MODEL_DRIVE_SUPPORT[SystemModelType.VSP_5600H]
    assert DriveFamily.SAS_HDD_10K in vsp5600h_support
    assert DriveFamily.SAS_HDD_7K2 in vsp5600h_support


def test_drive_serialization_and_spare_flag(phase3_env):
    """Verifies drive entity serialization and spare drive flag."""
    state = phase3_env["state"]
    drive = state.hardware.drives["DRV-00-22"]
    assert drive.is_spare is True

    d_dict = drive.to_dict()
    assert d_dict["is_spare"] is True
    assert d_dict["family"] == "NVMe-SSD"

    restored = PhysicalDrive.from_dict(d_dict)
    assert restored.drive_id == drive.drive_id
    assert restored.is_spare is True
