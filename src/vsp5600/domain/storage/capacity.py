"""Capacity Engine for VSP 5600 / VSP 5600H.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 44-50).
"""

import math
from typing import Tuple

from vsp5600.core.errors import PreconditionError
from vsp5600.domain.hardware.capabilities import DOCUMENTED_RAID_LAYOUTS


# Standard Block Size in Open Systems Emulation (OPEN-V)
BLOCK_SIZE_BYTES: int = 512
TRACK_SIZE_BLOCKS: int = 96               # 48 KB
CYLINDER_SIZE_BLOCKS: int = 15 * 96       # 1440 Blocks = 720 KB
MIN_LDEV_SIZE_BYTES: int = 48 * 1024      # Minimum 48 KB (1 track)
MAX_LDEV_SIZE_BYTES: int = 256 * 1024 * 1024 * 1024 * 1024  # Max 256 TB for DP-VOL


def align_capacity_to_block(size_bytes: int) -> int:
    """Rounds up capacity to standard 512-byte block boundary."""
    if size_bytes <= 0:
        return 0
    return math.ceil(size_bytes / BLOCK_SIZE_BYTES) * BLOCK_SIZE_BYTES


def calculate_raid_usable_capacity(
    raid_level: str,
    layout: str,
    single_drive_capacity_bytes: int
) -> Tuple[int, int]:
    """Calculates (total_raw_bytes, usable_bytes) for a documented RAID layout.
    
    Raises PreconditionError if the layout is not documented.
    """
    if raid_level not in DOCUMENTED_RAID_LAYOUTS:
        raise PreconditionError(f"Unsupported RAID level '{raid_level}'")
    
    layouts = DOCUMENTED_RAID_LAYOUTS[raid_level]
    if layout not in layouts:
        raise PreconditionError(f"Unsupported RAID layout '{layout}' for level '{raid_level}'")
    
    total_drives = layouts[layout]
    raw_capacity = total_drives * single_drive_capacity_bytes

    if raid_level == "RAID6":
        # 6D+2P or 14D+2P: data drives = total - 2
        data_drives = total_drives - 2
        usable_capacity = data_drives * single_drive_capacity_bytes
    elif raid_level == "RAID5":
        # 3D+1P or 7D+1P: data drives = total - 1
        data_drives = total_drives - 1
        usable_capacity = data_drives * single_drive_capacity_bytes
    elif raid_level == "RAID1":
        # 2D+2D or 4D+4D: data drives = total / 2
        data_drives = total_drives // 2
        usable_capacity = data_drives * single_drive_capacity_bytes
    else:
        raise PreconditionError(f"Invalid RAID type: {raid_level}")

    return raw_capacity, usable_capacity


def validate_ldev_capacity_request(
    requested_bytes: int,
    available_pool_or_pg_bytes: int,
    is_dp_vol: bool = True
) -> int:
    """Validates requested LDEV capacity against boundaries and substrate capacity."""
    if requested_bytes < MIN_LDEV_SIZE_BYTES:
        raise PreconditionError(
            f"Requested capacity {requested_bytes} B is below minimum {MIN_LDEV_SIZE_BYTES} B"
        )
    if requested_bytes > MAX_LDEV_SIZE_BYTES:
        raise PreconditionError(
            f"Requested capacity {requested_bytes} B exceeds maximum {MAX_LDEV_SIZE_BYTES} B (256 TB)"
        )
    
    # For basic LDEVs on physical parity groups, physical available capacity must be sufficient
    if not is_dp_vol:
        if requested_bytes > available_pool_or_pg_bytes:
            raise PreconditionError(
                f"Requested capacity {requested_bytes} B exceeds available Parity Group capacity {available_pool_or_pg_bytes} B"
            )

    return align_capacity_to_block(requested_bytes)
