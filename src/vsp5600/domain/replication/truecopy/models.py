"""TrueCopy (TC) Domain Models and Data Structures.

Authoritative source: Hitachi TrueCopy User Guide (MK-98RD9022-08).
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class TcPairStatus(str, Enum):
    """Documented TrueCopy Pair States (MK-98RD9022-08 p. 48-52)."""
    SMPL = "SMPL"                   # Simplex (Unpaired)
    COPY = "COPY"                   # Initial copy / delta resync in progress
    PAIR = "PAIR"                   # Synchronous replication active
    PSUS = "PSUS"                   # Suspended by primary / operator split
    SSUS = "SSUS"                   # Suspended by secondary / read-only split
    SSWS = "SSWS"                   # Suspended by secondary / write-enabled split (takeover)
    PSUE = "PSUE"                   # Suspended Error (Path failure or internal fault)


class TcFenceLevel(str, Enum):
    """Host write fencing behavior on path/synchronization failure."""
    NEVER = "NEVER"                 # Primary continues servicing writes; status becomes PSUS/PSUE
    DATA = "DATA"                   # Primary rejects writes if remote update cannot be confirmed (RPO=0)


class TcCopyPace(str, Enum):
    """Initial copy pace."""
    SLOW = "SLOW"                   # Pace 1 (Minimal impact on front-end I/O)
    MEDIUM = "MEDIUM"               # Pace 2 (Balanced)
    FAST = "FAST"                   # Pace 3 (Maximum throughput)


@dataclass
class TrueCopyPair:
    """Canonical representation of a TrueCopy Synchronous Remote Pair."""
    local_ldev_id: int                     # Primary LDEV
    remote_serial: int                     # Remote storage system serial
    remote_ldev_id: int                    # Remote target LDEV
    path_group_id: int                     # Remote path group ID (0..63)
    is_primary: bool = True                # True if local volume is P-VOL
    pair_status: TcPairStatus = TcPairStatus.COPY
    fence_level: TcFenceLevel = TcFenceLevel.NEVER
    copy_pace: TcCopyPace = TcCopyPace.FAST
    ctg_id: Optional[int] = None           # Consistency Group ID (0..255)
    sync_percentage: int = 0               # 0..100%
    created_at: float = 0.0
    last_suspended_at: Optional[float] = None

    @property
    def pair_id(self) -> str:
        role = "P" if self.is_primary else "S"
        return f"TC:{self.local_ldev_id:04X}:{self.remote_serial}:{self.remote_ldev_id:04X}:{role}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "local_ldev_id": self.local_ldev_id,
            "remote_serial": self.remote_serial,
            "remote_ldev_id": self.remote_ldev_id,
            "path_group_id": self.path_group_id,
            "is_primary": self.is_primary,
            "pair_status": getattr(self.pair_status, "value", str(self.pair_status)),
            "fence_level": getattr(self.fence_level, "value", str(self.fence_level)),
            "copy_pace": getattr(self.copy_pace, "value", str(self.copy_pace)),
            "ctg_id": self.ctg_id,
            "sync_percentage": self.sync_percentage,
            "created_at": self.created_at,
            "last_suspended_at": self.last_suspended_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TrueCopyPair":
        return cls(
            local_ldev_id=data["local_ldev_id"],
            remote_serial=data["remote_serial"],
            remote_ldev_id=data["remote_ldev_id"],
            path_group_id=data["path_group_id"],
            is_primary=data.get("is_primary", True),
            pair_status=TcPairStatus(data.get("pair_status", "COPY")),
            fence_level=TcFenceLevel(data.get("fence_level", "NEVER")),
            copy_pace=TcCopyPace(data.get("copy_pace", "FAST")),
            ctg_id=data.get("ctg_id"),
            sync_percentage=data.get("sync_percentage", 0),
            created_at=data.get("created_at", 0.0),
            last_suspended_at=data.get("last_suspended_at"),
        )
