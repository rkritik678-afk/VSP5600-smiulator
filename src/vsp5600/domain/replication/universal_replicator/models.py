"""Universal Replicator (UR) Domain Models and Data Structures.

Authoritative source: Hitachi Universal Replicator User Guide (MK-98RD9023-17).
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class UrPairStatus(str, Enum):
    """Documented Universal Replicator Pair States (MK-98RD9023-17 p. 50-56)."""
    SMPL = "SMPL"                   # Simplex (Unpaired)
    COPY = "COPY"                   # Initial synchronization
    PAIR = "PAIR"                   # Asynchronous replication active via journal
    PFUL = "PFUL"                   # Paired (Journal Full warning state)
    PSUS = "PSUS"                   # Suspended by primary / operator split
    SSUS = "SSUS"                   # Suspended by secondary
    PSUE = "PSUE"                   # Suspended Error
    PFUS = "PFUS"                   # Suspended due to Journal Full overflow
    SSWS = "SSWS"                   # Secondary volume write-enabled during suspension
    SUSPENDING = "Suspending"       # Transitioning to suspended
    DELETING = "Deleting"           # Transitioning to simplex


class UrJournalStatus(str, Enum):
    """Documented Universal Replicator Journal Operational States (p. 45)."""
    NORMAL = "NORMAL"               # Active and processing I/O
    STOPPED = "STOPPED"             # Journal processing paused
    HALTED = "HALTED"               # Journal halted due to error
    HOLD = "HOLD"                   # Inflow control active
    HOLDING = "HOLDING"             # Journal holding incoming writes
    HLDE = "HLDE"                   # Hold Error state
    ERROR = "ERROR"                 # Hardware/pool failure on journal-VOL


@dataclass
class UrJournal:
    """Canonical representation of a Universal Replicator Journal."""
    journal_id: int                         # 0..255 (max 256 journals)
    is_master: bool = True                  # True if Master (Primary); False if Restore (Secondary)
    journal_volume_ldevs: List[int] = field(default_factory=list) # Assigned Journal-VOLs
    data_volume_ldevs: List[int] = field(default_factory=list)    # Associated Data-VOLs
    mirror_ids: List[int] = field(default_factory=lambda: [0])    # Active mirror IDs (0..3)
    status: UrJournalStatus = UrJournalStatus.NORMAL
    usage_percentage: int = 0               # Current journal buffer fill percentage (0..100)
    inflow_control_threshold: int = 80      # Inflow control rate throttling (default: 80%)
    restore_warning_threshold: int = 80     # Restore journal warning threshold (default: 80%)
    restore_threshold: int = 70             # Restore start threshold (default: 70%)
    data_overflow_watch_seconds: int = 60   # Configurable overflow timer (0..600s, default 60s)

    @property
    def inflow_control(self) -> bool:
        return self.inflow_control_threshold == 80

    @inflow_control.setter
    def inflow_control(self, value: bool) -> None:
        self.inflow_control_threshold = 80 if value else 0

    @property
    def data_overflow_watch(self) -> int:
        return self.data_overflow_watch_seconds

    @data_overflow_watch.setter
    def data_overflow_watch(self, value: int) -> None:
        self.data_overflow_watch_seconds = value

    def to_dict(self) -> Dict[str, Any]:
        return {
            "journal_id": self.journal_id,
            "is_master": self.is_master,
            "journal_volume_ldevs": list(self.journal_volume_ldevs),
            "data_volume_ldevs": list(self.data_volume_ldevs),
            "mirror_ids": list(self.mirror_ids),
            "status": self.status.value,
            "usage_percentage": self.usage_percentage,
            "inflow_control_threshold": self.inflow_control_threshold,
            "restore_warning_threshold": self.restore_warning_threshold,
            "restore_threshold": self.restore_threshold,
            "data_overflow_watch_seconds": self.data_overflow_watch_seconds,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UrJournal":
        return cls(
            journal_id=data["journal_id"],
            is_master=data.get("is_master", True),
            journal_volume_ldevs=list(data.get("journal_volume_ldevs", [])),
            data_volume_ldevs=list(data.get("data_volume_ldevs", [])),
            mirror_ids=list(data.get("mirror_ids", [0])),
            status=UrJournalStatus(data.get("status", "NORMAL")),
            usage_percentage=data.get("usage_percentage", 0),
            inflow_control_threshold=data.get("inflow_control_threshold", 80),
            restore_warning_threshold=data.get("restore_warning_threshold", 80),
            restore_threshold=data.get("restore_threshold", 70),
            data_overflow_watch_seconds=data.get("data_overflow_watch_seconds", 60),
        )


@dataclass
class UniversalReplicatorPair:
    """Canonical representation of a Universal Replicator Asynchronous Pair."""
    local_ldev_id: int
    remote_serial: int
    remote_ldev_id: int
    journal_id: int
    mirror_id: int = 0                      # 0..3
    path_group_id: int = 0
    is_primary: bool = True
    pair_status: UrPairStatus = UrPairStatus.COPY
    ctg_id: Optional[int] = None           # 0..255
    sync_percentage: int = 0
    created_at: float = 0.0
    last_suspended_at: Optional[float] = None

    @property
    def pair_id(self) -> str:
        role = "P" if self.is_primary else "S"
        return f"UR:{self.local_ldev_id:04X}:J{self.journal_id}:M{self.mirror_id}:{role}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "local_ldev_id": self.local_ldev_id,
            "remote_serial": self.remote_serial,
            "remote_ldev_id": self.remote_ldev_id,
            "journal_id": self.journal_id,
            "mirror_id": self.mirror_id,
            "path_group_id": self.path_group_id,
            "is_primary": self.is_primary,
            "pair_status": getattr(self.pair_status, "value", str(self.pair_status)),
            "ctg_id": self.ctg_id,
            "sync_percentage": self.sync_percentage,
            "created_at": self.created_at,
            "last_suspended_at": self.last_suspended_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UniversalReplicatorPair":
        return cls(
            local_ldev_id=data["local_ldev_id"],
            remote_serial=data["remote_serial"],
            remote_ldev_id=data["remote_ldev_id"],
            journal_id=data["journal_id"],
            mirror_id=data.get("mirror_id", 0),
            path_group_id=data.get("path_group_id", 0),
            is_primary=data.get("is_primary", True),
            pair_status=UrPairStatus(data.get("pair_status", "COPY")),
            ctg_id=data.get("ctg_id"),
            sync_percentage=data.get("sync_percentage", 0),
            created_at=data.get("created_at", 0.0),
            last_suspended_at=data.get("last_suspended_at"),
        )
