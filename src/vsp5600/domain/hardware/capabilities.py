"""Hardware Capabilities and Limits for VSP 5600 / VSP 5600H.

Authoritative source: Virtual Storage Platform 5000 Series Hardware Guide (MK-98RD9013-10).
"""

from dataclasses import dataclass
from typing import Dict, List, Set

from vsp5600.domain.hardware.models import DriveBoxType, DriveFamily, SystemModelType


@dataclass(frozen=True)
class HardwareLimits:
    """Documented hardware limits for VSP 5600/5600H."""
    # Node Pair Scaling
    MIN_NODES: int = 2
    MAX_NODES: int = 8                       # Up to 4 Node Pairs (8 MP blades)
    MIN_NODE_PAIRS: int = 1
    MAX_NODE_PAIRS: int = 4

    # Drive Limits
    MAX_DRIVES_VSP5600: int = 2304           # Max NVMe/SSD on VSP 5600
    MAX_DRIVES_VSP5600H: int = 2304          # Max SAS/HDD/SSD on VSP 5600H
    MAX_DRIVE_BOXES: int = 96                # Max drive boxes connected via DKBN/HIE

    # Cache Memory Limits (GB)
    MIN_CACHE_GB: int = 256
    MAX_CACHE_GB: int = 12288                # Up to 12 TB (12,288 GB) on 8-node configuration
    MIN_SHARED_MEMORY_GB: int = 64
    MAX_SHARED_MEMORY_GB: int = 1024

    # Storage Substrate Limits
    MAX_PARITY_GROUPS: int = 1024            # Max physical parity groups
    MAX_STORAGE_POOLS: int = 128             # Pool IDs 0 to 127
    MAX_LDEVS: int = 65280                   # Total system maximum volumes (0x0000 to 0xFFFF)
    MAX_RESOURCE_GROUPS: int = 1024          # Resource Group IDs 0 to 1023 (0 = meta_resource)
    MAX_CONCURRENT_QUICK_FORMATS: int = 72   # Up to 72 parity groups concurrent quick format


# Documented RAID Layouts and Drive counts (MK-98RD9015-13 p. 44)
DOCUMENTED_RAID_LAYOUTS: Dict[str, Dict[str, int]] = {
    # RAID Level -> Layout -> Drive Count
    "RAID6": {
        "6D+2P": 8,
        "14D+2P": 16,
    },
    "RAID5": {
        "3D+1P": 4,
        "7D+1P": 8,
    },
    "RAID1": {
        "2D+2D": 4,
        "4D+4D": 8,
    },
}

# Supported Drive Families per System Model
MODEL_DRIVE_SUPPORT: Dict[SystemModelType, Set[DriveFamily]] = {
    SystemModelType.VSP_5600: {
        DriveFamily.NVME_SSD,
        DriveFamily.SAS_SSD,
        DriveFamily.FMD_DC2,
    },
    SystemModelType.VSP_5600H: {
        DriveFamily.NVME_SSD,
        DriveFamily.SAS_SSD,
        DriveFamily.FMD_DC2,
        DriveFamily.SAS_HDD_10K,
        DriveFamily.SAS_HDD_7K2,
    },
}

# Drive Box slot counts
DRIVE_BOX_CAPACITY: Dict[DriveBoxType, int] = {
    DriveBoxType.NBX: 24,
    DriveBoxType.FBX: 12,
    DriveBoxType.SBX: 24,
    DriveBoxType.UBX: 60,
}
