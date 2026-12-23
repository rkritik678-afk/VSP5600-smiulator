"""Connectivity Validation and Referential Integrity Rules.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 110-145).
"""

import re
from typing import Any, Dict, List, Optional

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.connectivity.models import (
    ConnectivityTopology,
    FrontEndPort,
    HostGroup,
    HostInitiator,
    HostMode,
    LunMapping,
    PortState,
)
from vsp5600.domain.storage.models import LdevStatus

# Documented Limits (MK-98RD9015-13)
MAX_HOST_GROUPS_PER_PORT: int = 255        # 0 to 254 (p. 111)
MAX_LUNS_PER_HOST_GROUP: int = 2048        # LUN IDs 0 to 2047 (p. 112)
WWN_PATTERN = re.compile(r"^[0-9A-Fa-f]{16}$")
WWN_DELIMITED_PATTERN = re.compile(r"^([0-9A-Fa-f]{2}[:-]){7}([0-9A-Fa-f]{2})$")


def normalize_wwn(raw_wwn: str) -> str:
    """Normalizes 16-hex WWPN/WWNN (e.g. '50:06:0e:80:12:34:56:00' -> '50060E8012345600')."""
    cleaned = raw_wwn.replace(":", "").replace("-", "").replace(".", "").strip().upper()
    if not WWN_PATTERN.match(cleaned):
        raise PreconditionError(
            f"Invalid WWN format: '{raw_wwn}'. Must be 16 hexadecimal digits (64-bit Fibre Channel WWN)."
        )
    return cleaned


def validate_host_group_creation(
    port_id: str,
    host_group_id: int,
    connectivity: ConnectivityTopology
) -> None:
    """Validates Host Group creation parameters against port and boundary limits."""
    if port_id not in connectivity.ports:
        raise ResourceNotFoundError("Port", port_id)

    port = connectivity.ports[port_id]
    if host_group_id < 0 or host_group_id >= MAX_HOST_GROUPS_PER_PORT:
        raise PreconditionError(
            f"Host Group ID {host_group_id} out of documented range (0..{MAX_HOST_GROUPS_PER_PORT - 1}) on port {port_id}"
        )

    hg_key = f"{port_id}:{host_group_id}"
    if hg_key in connectivity.host_groups:
        raise PreconditionError(f"Host Group '{hg_key}' already exists on port {port_id}")

    if len(port.host_group_ids) >= MAX_HOST_GROUPS_PER_PORT:
        raise PreconditionError(f"Maximum host groups ({MAX_HOST_GROUPS_PER_PORT}) reached on port {port_id}")


def validate_lun_mapping(
    port_id: str,
    host_group_id: int,
    lun_id: int,
    ldev_id: int,
    connectivity: ConnectivityTopology,
    storage: Any
) -> None:
    """Validates binding an LDEV to a LUN ID within a Host Group."""
    hg_key = f"{port_id}:{host_group_id}"
    if hg_key not in connectivity.host_groups:
        raise ResourceNotFoundError("Host Group", hg_key)

    if ldev_id not in storage.ldevs:
        raise ResourceNotFoundError("LDEV", f"0x{ldev_id:04X}")

    if lun_id < 0 or lun_id >= MAX_LUNS_PER_HOST_GROUP:
        raise PreconditionError(
            f"LUN ID {lun_id} out of documented range (0..{MAX_LUNS_PER_HOST_GROUP - 1})"
        )

    hg = connectivity.host_groups[hg_key]
    if lun_id in hg.lun_mappings:
        existing_mapping = hg.lun_mappings[lun_id]
        raise PreconditionError(
            f"LUN ID {lun_id} is already mapped to LDEV 0x{existing_mapping.ldev_id:04X} in Host Group '{hg_key}'"
        )

    # Check if LDEV is already mapped in this Host Group under a different LUN
    for m in hg.lun_mappings.values():
        if m.ldev_id == ldev_id:
            raise PreconditionError(
                f"LDEV 0x{ldev_id:04X} is already mapped to LUN {m.lun_id} in Host Group '{hg_key}'"
            )

    ldev = storage.ldevs[ldev_id]
    if ldev.is_pool_vol:
        raise PreconditionError(f"LDEV 0x{ldev_id:04X} is designated as a Pool-VOL and cannot be mapped to a host")
    if ldev.status == LdevStatus.BLK:
        raise PreconditionError(f"LDEV 0x{ldev_id:04X} is in BLK (Blocked) state and cannot be mapped")


def validate_initiator_registration(
    port_id: str,
    host_group_id: int,
    initiator_id: str,
    connectivity: ConnectivityTopology
) -> str:
    """Validates and normalizes initiator identity before associating with a host group."""
    hg_key = f"{port_id}:{host_group_id}"
    if hg_key not in connectivity.host_groups:
        raise ResourceNotFoundError("Host Group", hg_key)

    port = connectivity.ports[port_id]
    if port.protocol == "FC":
        normalized = normalize_wwn(initiator_id)
    else:
        normalized = initiator_id.strip()

    hg = connectivity.host_groups[hg_key]
    if normalized in hg.registered_initiators:
        raise PreconditionError(
            f"Initiator '{normalized}' is already registered in Host Group '{hg_key}'"
        )

    return normalized
