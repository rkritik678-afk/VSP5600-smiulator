"""Global-Active Device (GAD) Domain Models and Data Structures.

Authoritative source: Hitachi Global-Active Device User Guide (MK-98RD9024-19).
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class GadPairStatus(str, Enum):
    """Documented GAD Pair Operational States (MK-98RD9024-19 p. 60-65)."""
    SMPL = "SMPL"                   # Simplex (Unpaired)
    COPY = "COPY"                   # Initial copy synchronization
    PAIR = "PAIR"                   # Active-Active continuous mirrored replication
    PSUS = "PSUS"                   # Suspended by primary / operator split
    SSUS = "SSUS"                   # Suspended by secondary
    PSUE = "PSUE"                   # Suspended Error (Quorum or path loss)
    SSWS = "SSWS"                   # Secondary volume write-enabled during takeover


class GadIoMode(str, Enum):
    """Documented GAD Host I/O Modes (p. 66).
    
    CRITICAL: Maintained independently from GadPairStatus.
    """
    MIRROR = "Mirror"               # Active-Active concurrent read/write across both sites
    LOCAL = "Local"                 # Read/Write permitted only at local site
    BLOCK = "Block"                 # Host I/O blocked at this site


class QuorumDiskStatus(str, Enum):
    """Quorum disk operational and heartbeat status."""
    NORMAL = "NORMAL"               # Heartbeat healthy; quorum available for arbitration
    COMM_LOST = "COMM_LOST"         # Quorum link heartbeat failed
    BLOCKED = "BLOCKED"             # Quorum disk administratively blocked
    FAILED = "FAILED"               # Quorum disk hardware / storage fault


@dataclass
class QuorumDisk:
    """Canonical representation of a GAD Quorum Disk (MK-98RD9024-19 p. 40-44)."""
    quorum_id: int                          # 0..31 (max 32 quorum disks)
    remote_serial: int                      # Remote partner storage system serial
    status: QuorumDiskStatus = QuorumDiskStatus.NORMAL
    read_response_guaranteed_sec: int = 40  # 2..45s (default 40s)
    comm_window_sec: int = 5                # 5-second communication timeout
    external_ldev_id: Optional[int] = None  # Underlying external or witness volume ID
    last_heartbeat_at: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quorum_id": self.quorum_id,
            "remote_serial": self.remote_serial,
            "status": getattr(self.status, "value", str(self.status)),
            "read_response_guaranteed_sec": self.read_response_guaranteed_sec,
            "comm_window_sec": self.comm_window_sec,
            "external_ldev_id": self.external_ldev_id,
            "last_heartbeat_at": self.last_heartbeat_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuorumDisk":
        return cls(
            quorum_id=data["quorum_id"],
            remote_serial=data["remote_serial"],
            status=QuorumDiskStatus(data.get("status", "NORMAL")),
            read_response_guaranteed_sec=data.get("read_response_guaranteed_sec", 40),
            comm_window_sec=data.get("comm_window_sec", 5),
            external_ldev_id=data.get("external_ldev_id"),
            last_heartbeat_at=data.get("last_heartbeat_at", 0.0),
        )


@dataclass
class GadPair:
    """Canonical representation of a Global-Active Device Active-Active Pair."""
    local_ldev_id: int
    remote_serial: int
    remote_ldev_id: int
    quorum_id: int                          # Quorum Disk ID (0..31)
    path_group_id: int                      # Remote Path Group (0..255)
    is_primary: bool = True
    pair_status: GadPairStatus = GadPairStatus.COPY
    io_mode: GadIoMode = GadIoMode.LOCAL    # Independent I/O Mode
    virtual_ldev_id: Optional[int] = None   # VSM Virtual LDEV ID for cross-site ALUA
    ctg_id: Optional[int] = None            # Consistency Group ID (0..1023)
    sync_percentage: int = 0
    created_at: float = 0.0
    last_quorum_check_at: Optional[float] = None

    @property
    def pair_id(self) -> str:
        role = "P" if self.is_primary else "S"
        return f"GAD:{self.local_ldev_id:04X}:{self.remote_serial}:{self.remote_ldev_id:04X}:Q{self.quorum_id}:{role}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "local_ldev_id": self.local_ldev_id,
            "remote_serial": self.remote_serial,
            "remote_ldev_id": self.remote_ldev_id,
            "quorum_id": self.quorum_id,
            "path_group_id": self.path_group_id,
            "is_primary": self.is_primary,
            "pair_status": getattr(self.pair_status, "value", str(self.pair_status)),
            "io_mode": getattr(self.io_mode, "value", str(self.io_mode)),
            "virtual_ldev_id": self.virtual_ldev_id,
            "ctg_id": self.ctg_id,
            "sync_percentage": self.sync_percentage,
            "created_at": self.created_at,
            "last_quorum_check_at": self.last_quorum_check_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GadPair":
        return cls(
            local_ldev_id=data["local_ldev_id"],
            remote_serial=data["remote_serial"],
            remote_ldev_id=data["remote_ldev_id"],
            quorum_id=data["quorum_id"],
            path_group_id=data["path_group_id"],
            is_primary=data.get("is_primary", True),
            pair_status=GadPairStatus(data.get("pair_status", "COPY")),
            io_mode=GadIoMode(data.get("io_mode", "LOCAL")),
            virtual_ldev_id=data.get("virtual_ldev_id"),
            ctg_id=data.get("ctg_id"),
            sync_percentage=data.get("sync_percentage", 0),
            created_at=data.get("created_at", 0.0),
            last_quorum_check_at=data.get("last_quorum_check_at"),
        )
