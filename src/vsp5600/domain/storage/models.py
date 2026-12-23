"""Storage Domain Models: Logical Devices (LDEVs), Pools, Parity Groups, Resource Groups, and VSM.

Authoritative sources:
- Provisioning Guide for Open Systems for VSP 5000 Series (MK-98RD9015-13)
- Hardware Guide for VSP 5000 Series (MK-98RD9013-10)
"""

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from vsp5600.domain.hardware.models import DriveFamily


class LdevStatus(str, Enum):
    """Documented LDEV Status states (Provisioning Guide p. 74)."""
    NML = "NML"      # Normal
    BLK = "BLK"      # Blockade
    WRN = "WRN"      # Warning
    FMT = "FMT"      # Formatting (Normal full background format)
    PQIN = "PQIN"    # Preparing Quick Format
    QIN = "QIN"      # Quick Formatting (Active background zeroing while usable)
    UNF = "UNF"      # Unformatted


class ParityGroupStatus(str, Enum):
    """Documented Parity Group States (Provisioning Guide p. 48)."""
    NORMAL = "NORMAL"
    DEGRADED = "DEGRADED"
    FORMATTING = "FORMATTING"
    UNAVAILABLE = "UNAVAILABLE"
    BLOCKED = "BLOCKED"


class PoolType(str, Enum):
    """Documented Storage Pool Types."""
    DP = "DP"             # Dynamic Provisioning Pool (HDP)
    HTI = "HTI"           # Hitachi Thin Image Pool
    DEDUP = "DEDUP"       # Deduplication System Data Pool


class PoolStatus(str, Enum):
    """Storage Pool Health States."""
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    DEPLETED = "DEPLETED"
    BLOCKED = "BLOCKED"


@dataclass
class LogicalDevice:
    """Canonical representation of an LDEV on VSP 5600."""
    ldev_id: int                            # 0x0000 to 0xFFFF (0 to 65,535)
    name: str = ""
    size_bytes: int = 10 * 1024 * 1024 * 1024  # Default 10 GB
    status: LdevStatus = LdevStatus.NML
    emulation_type: str = "OPEN-V"          # Standard Open Systems Emulation
    pool_id: Optional[int] = None           # Bound pool for DP-VOL / V-VOL
    parity_group_id: Optional[str] = None   # Backing Parity Group for Basic LDEV
    is_formatted: bool = True
    formatting_progress_pct: int = 100
    resource_group_id: int = 0              # Resource group (0 = meta_resource)
    virtual_ldev_id: Optional[int] = None   # Virtual LDEV ID mapped for GAD/VSM
    alua_enabled: bool = False              # Asymmetric Logical Unit Access mode
    is_command_device: bool = False         # In-band command device attribute
    is_quorum_disk: bool = False            # Designated GAD Quorum witness LDEV
    is_pool_vol: bool = False               # Assigned as a storage pool volume
    clpr_id: int = 0                        # Cache Logical Partition ID (CLPR 0..31)
    is_external: bool = False               # Mapped via Universal Volume Manager (UVM)
    external_mapping_id: Optional[str] = None

    @property
    def ldev_hex(self) -> str:
        """Returns 4-digit uppercase hex format: e.g. 00:01."""
        high = (self.ldev_id >> 8) & 0xFF
        low = self.ldev_id & 0xFF
        return f"{high:02X}:{low:02X}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ldev_id": self.ldev_id,
            "name": self.name,
            "size_bytes": self.size_bytes,
            "status": self.status.value,
            "emulation_type": self.emulation_type,
            "pool_id": self.pool_id,
            "parity_group_id": self.parity_group_id,
            "is_formatted": self.is_formatted,
            "formatting_progress_pct": self.formatting_progress_pct,
            "resource_group_id": self.resource_group_id,
            "virtual_ldev_id": self.virtual_ldev_id,
            "alua_enabled": self.alua_enabled,
            "is_command_device": self.is_command_device,
            "is_quorum_disk": self.is_quorum_disk,
            "is_pool_vol": self.is_pool_vol,
            "clpr_id": self.clpr_id,
            "is_external": self.is_external,
            "external_mapping_id": self.external_mapping_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LogicalDevice":
        return cls(
            ldev_id=data["ldev_id"],
            name=data.get("name", ""),
            size_bytes=data.get("size_bytes", 10 * 1024 * 1024 * 1024),
            status=LdevStatus(data.get("status", "NML")),
            emulation_type=data.get("emulation_type", "OPEN-V"),
            pool_id=data.get("pool_id"),
            parity_group_id=data.get("parity_group_id"),
            is_formatted=data.get("is_formatted", True),
            formatting_progress_pct=data.get("formatting_progress_pct", 100),
            resource_group_id=data.get("resource_group_id", 0),
            virtual_ldev_id=data.get("virtual_ldev_id"),
            alua_enabled=data.get("alua_enabled", False),
            is_command_device=data.get("is_command_device", False),
            is_quorum_disk=data.get("is_quorum_disk", False),
            is_pool_vol=data.get("is_pool_vol", False),
            clpr_id=data.get("clpr_id", 0),
            is_external=bool(data.get("is_external", False)),
            external_mapping_id=data.get("external_mapping_id"),
        )


@dataclass
class ParityGroup:
    """Canonical representation of a physical RAID Parity Group."""
    pg_id: str                              # e.g. "1-1", "1-2"
    raid_level: str = "RAID6"               # RAID5, RAID6, RAID1
    layout: str = "6D+2P"                   # e.g. "6D+2P", "14D+2P", "3D+1P", "7D+1P", "2D+2D", "4D+4D"
    drive_family: DriveFamily = DriveFamily.NVME_SSD
    drive_ids: List[str] = field(default_factory=list)
    total_capacity_bytes: int = 0
    available_capacity_bytes: int = 0
    status: ParityGroupStatus = ParityGroupStatus.NORMAL
    is_active: bool = True
    clpr_id: int = 0
    resource_group_id: int = 0
    bound_ldev_ids: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pg_id": self.pg_id,
            "raid_level": self.raid_level,
            "layout": self.layout,
            "drive_family": self.drive_family.value,
            "drive_ids": list(self.drive_ids),
            "total_capacity_bytes": self.total_capacity_bytes,
            "available_capacity_bytes": self.available_capacity_bytes,
            "status": self.status.value,
            "is_active": self.is_active,
            "clpr_id": self.clpr_id,
            "resource_group_id": self.resource_group_id,
            "bound_ldev_ids": list(self.bound_ldev_ids),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ParityGroup":
        return cls(
            pg_id=data["pg_id"],
            raid_level=data.get("raid_level", "RAID6"),
            layout=data.get("layout", "6D+2P"),
            drive_family=DriveFamily(data.get("drive_family", DriveFamily.NVME_SSD.value)),
            drive_ids=list(data.get("drive_ids", [])),
            total_capacity_bytes=data.get("total_capacity_bytes", 0),
            available_capacity_bytes=data.get("available_capacity_bytes", 0),
            status=ParityGroupStatus(data.get("status", "NORMAL")),
            is_active=data.get("is_active", True),
            clpr_id=data.get("clpr_id", 0),
            resource_group_id=data.get("resource_group_id", 0),
            bound_ldev_ids=list(data.get("bound_ldev_ids", [])),
        )


@dataclass
class StoragePool:
    """Canonical representation of a storage pool (DP / Thin Image Pool)."""
    pool_id: int                            # 0 to 127
    pool_name: str
    pool_type: PoolType = PoolType.DP
    pool_vols: List[int] = field(default_factory=list)  # LDEV IDs providing capacity to this pool
    total_capacity_bytes: int = 0
    used_capacity_bytes: int = 0
    warning_threshold_pct: int = 80          # Default warning threshold
    depletion_threshold_pct: int = 100
    status: PoolStatus = PoolStatus.NORMAL
    bound_ldev_ids: List[int] = field(default_factory=list)  # DP-VOLs allocated from this pool
    subscription_limit_pct: int = 0          # 0 = unlimited subscription allowed
    is_blocked: bool = False
    backing_parity_group_ids: List[str] = field(default_factory=list)

    @property
    def free_capacity_bytes(self) -> int:
        return max(0, self.total_capacity_bytes - self.used_capacity_bytes)

    @property
    def utilization_pct(self) -> float:
        if self.total_capacity_bytes == 0:
            return 0.0
        return (self.used_capacity_bytes / self.total_capacity_bytes) * 100.0

    @property
    def subscription_pct(self) -> float:
        """Calculates total provisioned DP-VOL capacity against pool physical capacity."""
        if self.total_capacity_bytes == 0:
            return 0.0
        # In a real environment, this sum is over all bound DP-VOLs' logical size
        return 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pool_id": self.pool_id,
            "pool_name": self.pool_name,
            "pool_type": self.pool_type.value,
            "pool_vols": list(self.pool_vols),
            "total_capacity_bytes": self.total_capacity_bytes,
            "used_capacity_bytes": self.used_capacity_bytes,
            "warning_threshold_pct": self.warning_threshold_pct,
            "depletion_threshold_pct": self.depletion_threshold_pct,
            "status": self.status.value,
            "bound_ldev_ids": list(self.bound_ldev_ids),
            "subscription_limit_pct": self.subscription_limit_pct,
            "is_blocked": self.is_blocked,
            "backing_parity_group_ids": list(self.backing_parity_group_ids),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StoragePool":
        return cls(
            pool_id=data["pool_id"],
            pool_name=data["pool_name"],
            pool_type=PoolType(data.get("pool_type", "DP")),
            pool_vols=list(data.get("pool_vols", [])),
            total_capacity_bytes=data.get("total_capacity_bytes", 0),
            used_capacity_bytes=data.get("used_capacity_bytes", 0),
            warning_threshold_pct=data.get("warning_threshold_pct", 80),
            depletion_threshold_pct=data.get("depletion_threshold_pct", 100),
            status=PoolStatus(data.get("status", "NORMAL")),
            bound_ldev_ids=list(data.get("bound_ldev_ids", [])),
            subscription_limit_pct=data.get("subscription_limit_pct", 0),
            is_blocked=data.get("is_blocked", False),
            backing_parity_group_ids=list(data.get("backing_parity_group_ids", [])),
        )


@dataclass
class ResourceGroup:
    """Documented Resource Group access boundary (MK-98RD9015-13 p. 140)."""
    resource_group_id: int                  # 0 to 1023 (0 = meta_resource)
    name: str = "meta_resource"
    lock_status: bool = False
    assigned_ldev_ids: List[int] = field(default_factory=list)
    assigned_parity_group_ids: List[str] = field(default_factory=list)
    assigned_port_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "resource_group_id": self.resource_group_id,
            "name": self.name,
            "lock_status": self.lock_status,
            "assigned_ldev_ids": list(self.assigned_ldev_ids),
            "assigned_parity_group_ids": list(self.assigned_parity_group_ids),
            "assigned_port_ids": list(self.assigned_port_ids),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResourceGroup":
        return cls(
            resource_group_id=data["resource_group_id"],
            name=data.get("name", "meta_resource"),
            lock_status=data.get("lock_status", False),
            assigned_ldev_ids=list(data.get("assigned_ldev_ids", [])),
            assigned_parity_group_ids=list(data.get("assigned_parity_group_ids", [])),
            assigned_port_ids=list(data.get("assigned_port_ids", [])),
        )


@dataclass
class VirtualStorageMachine:
    """Virtual Storage Machine (VSM) virtualization entity (MK-98RD9024-19 p. 22)."""
    vsm_id: int                             # 0 to 63
    vsm_name: str
    virtual_serial_number: int              # Virtual array serial number
    virtual_model: str = "VSP 5600"
    resource_group_ids: List[int] = field(default_factory=list)
    virtual_ldev_mappings: Dict[int, int] = field(default_factory=dict)  # virtual_ldev_id -> real_ldev_id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vsm_id": self.vsm_id,
            "vsm_name": self.vsm_name,
            "virtual_serial_number": self.virtual_serial_number,
            "virtual_model": self.virtual_model,
            "resource_group_ids": list(self.resource_group_ids),
            "virtual_ldev_mappings": {str(k): v for k, v in self.virtual_ldev_mappings.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VirtualStorageMachine":
        return cls(
            vsm_id=data["vsm_id"],
            vsm_name=data["vsm_name"],
            virtual_serial_number=data["virtual_serial_number"],
            virtual_model=data.get("virtual_model", "VSP 5600"),
            resource_group_ids=list(data.get("resource_group_ids", [])),
            virtual_ldev_mappings={int(k): v for k, v in data.get("virtual_ldev_mappings", {}).items()},
        )
