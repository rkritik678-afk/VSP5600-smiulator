"""Thin Image (TI) Domain Models and Data Structures.

Authoritative source: Hitachi Thin Image User Guide (MK-98RD9020-16).
"""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional


class TiPairStatus(str, Enum):
    """Documented Thin Image Pair States (MK-98RD9020-16 p. 55-58)."""
    SMPL = "SMPL"                   # Simplex (Unpaired)
    SMPL_PD = "SMPL(PD)"            # Simplex Pending Deletion
    COPY = "COPY"                   # Synchronizing / Restoring
    PAIR = "PAIR"                   # Paired (Active CoW protection)
    PFUL = "PFUL"                   # Pool Full
    PSUS = "PSUS"                   # Suspended / Split snapshot taken
    PFUS = "PFUS"                   # Suspended due to Pool Full
    PSUS_SP = "PSUS(SP)"            # Split in progress
    COPY_RS_R = "COPY(RS-R)"        # Reverse restore copy in progress (RCPY)
    PSUE = "PSUE"                   # Suspended Error


class TiPairType(str, Enum):
    """Thin Image pair operation type."""
    SNAPSHOT = "SNAPSHOT"           # Copy-on-Write snapshot (pointer-based)
    CLONE = "CLONE"                 # Full-copy background clone


@dataclass
class ThinImagePair:
    """Canonical representation of a Thin Image Snapshot/Clone relationship."""
    pvol_ldev_id: int
    svol_ldev_id: Optional[int]
    snapshot_pool_id: int
    snapshot_id: int                        # Snapshot ID 0..1023 per P-VOL
    pair_type: TiPairType = TiPairType.SNAPSHOT
    pair_status: TiPairStatus = TiPairStatus.PAIR
    group_name: str = ""                    # Snapshot group name
    ctg_id: Optional[int] = None            # Consistency group ID (0..2047)
    parent_snapshot_id: Optional[int] = None # For snapshot tree/cascade
    sync_percentage: int = 100              # For clone or restore progression
    created_at: float = 0.0
    split_at: Optional[float] = None
    stored_data_bytes: int = 0              # Capacity of CoW delta pages stored in pool

    @property
    def pool_id(self) -> int:
        return self.snapshot_pool_id

    @pool_id.setter
    def pool_id(self, value: int) -> None:
        self.snapshot_pool_id = value

    @property
    def snapshot_group_name(self) -> str:
        return self.group_name

    @snapshot_group_name.setter
    def snapshot_group_name(self, value: str) -> None:
        self.group_name = value

    @property
    def pair_id(self) -> str:
        svol_str = f"{self.svol_ldev_id:04X}" if self.svol_ldev_id is not None else "NONE"
        return f"{self.pvol_ldev_id:04X}:{svol_str}:SNAP{self.snapshot_id}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pvol_ldev_id": self.pvol_ldev_id,
            "svol_ldev_id": self.svol_ldev_id,
            "snapshot_pool_id": self.snapshot_pool_id,
            "snapshot_id": self.snapshot_id,
            "pair_type": getattr(self.pair_type, "value", str(self.pair_type)),
            "pair_status": getattr(self.pair_status, "value", str(self.pair_status)),
            "group_name": self.group_name,
            "ctg_id": self.ctg_id,
            "parent_snapshot_id": self.parent_snapshot_id,
            "sync_percentage": self.sync_percentage,
            "created_at": self.created_at,
            "split_at": self.split_at,
            "stored_data_bytes": self.stored_data_bytes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ThinImagePair":
        return cls(
            pvol_ldev_id=data["pvol_ldev_id"],
            svol_ldev_id=data["svol_ldev_id"],
            snapshot_pool_id=data["snapshot_pool_id"],
            snapshot_id=data["snapshot_id"],
            pair_type=TiPairType(data.get("pair_type", "SNAPSHOT")),
            pair_status=TiPairStatus(data.get("pair_status", "PAIR")),
            group_name=data.get("group_name", ""),
            ctg_id=data.get("ctg_id"),
            parent_snapshot_id=data.get("parent_snapshot_id"),
            sync_percentage=data.get("sync_percentage", 100),
            created_at=data.get("created_at", 0.0),
            split_at=data.get("split_at"),
            stored_data_bytes=data.get("stored_data_bytes", 0),
        )
