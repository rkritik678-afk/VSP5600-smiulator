"""Common volume role and compatibility validation for replication.

Authoritative source: Provisioning Guide (MK-98RD9015-13) & User Guides for SI/TI/TC/UR/GAD.
"""

from typing import Any
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.storage.models import LdevStatus


def validate_ldev_for_replication(
    ldev_id: int,
    storage: Any,
    role: str = "P-VOL"
) -> None:
    """Validates that an LDEV exists, is formatted, and is not blocked or in an invalid state."""
    if ldev_id not in storage.ldevs:
        raise ResourceNotFoundError("Logical Device (LDEV)", f"0x{ldev_id:04X}")

    ldev = storage.ldevs[ldev_id]
    if ldev.status == LdevStatus.BLK:
        raise PreconditionError(
            f"Cannot use LDEV 0x{ldev_id:04X} as {role}: volume status is BLOCKED (BLK)"
        )
    if ldev.status == LdevStatus.UNF:
        raise PreconditionError(
            f"Cannot use LDEV 0x{ldev_id:04X} as {role}: volume is UNFORMATTED (UNF)"
        )
    if ldev.status == LdevStatus.FMT:
        raise PreconditionError(
            f"Cannot use LDEV 0x{ldev_id:04X} as {role}: volume is currently FORMATTING (FMT)"
        )
    if ldev.is_command_device:
        raise PreconditionError(
            f"Cannot use LDEV 0x{ldev_id:04X} as {role}: volume is configured as a Command Device"
        )
    if ldev.is_pool_vol:
        raise PreconditionError(
            f"Cannot use LDEV 0x{ldev_id:04X} as {role}: volume is assigned as a Pool-VOL"
        )


def validate_capacity_match(pvol_id: int, svol_id: int, storage: Any) -> None:
    """Validates that P-VOL and S-VOL have identical capacity for block-level replication (SI/TC/UR/GAD)."""
    pvol = storage.ldevs[pvol_id]
    svol = storage.ldevs[svol_id]

    if pvol.size_bytes != svol.size_bytes:
        raise PreconditionError(
            f"Capacity mismatch between P-VOL 0x{pvol_id:04X} ({pvol.size_bytes} bytes) "
            f"and S-VOL 0x{svol_id:04X} ({svol.size_bytes} bytes)",
            ssb1="205B", ssb2="2310"
        )
