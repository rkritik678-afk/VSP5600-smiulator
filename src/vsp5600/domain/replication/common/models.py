"""Common Replication Data Models and Structures for VSP 5600 / VSP 5600H.

Authoritative sources:
- ShadowImage User Guide (MK-98RD9021-16)
- Thin Image User Guide (MK-98RD9020-16)
- TrueCopy User Guide (MK-98RD9022-08)
- Universal Replicator User Guide (MK-98RD9023-17)
- Global-Active Device User Guide (MK-98RD9024-19)
- Command Control Interface Command Reference (MK-90RD7009-76)
- Block Storage REST API Reference (MK-26VSP1B027-04)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set


class ReplicationType(str, Enum):
    """Documented Hitachi Replication Product Types."""
    SHADOWIMAGE = "SI"
    THIN_IMAGE = "TI"
    TRUECOPY = "TC"
    UNIVERSAL_REPLICATOR = "UR"
    GLOBAL_ACTIVE_DEVICE = "GAD"


class RemotePathStatus(str, Enum):
    """Operational status of remote FC/iSCSI replication paths."""
    NORMAL = "NORMAL"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"


@dataclass
class RemotePath:
    """Individual physical/logical link between local and remote port."""
    path_id: str                            # e.g. "CL1-A:CL1-A"
    local_port_id: str                      # Local front-end or bidirectional port
    remote_port_id: str                     # Remote system port
    status: RemotePathStatus = RemotePathStatus.NORMAL
    rtt_ms: int = 1                         # Round trip time in milliseconds (1..500 ms)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path_id": self.path_id,
            "local_port_id": self.local_port_id,
            "remote_port_id": self.remote_port_id,
            "status": self.status.value,
            "rtt_ms": self.rtt_ms,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RemotePath":
        return cls(
            path_id=data["path_id"],
            local_port_id=data["local_port_id"],
            remote_port_id=data["remote_port_id"],
            status=RemotePathStatus(data.get("status", "NORMAL")),
            rtt_ms=data.get("rtt_ms", 1),
        )


@dataclass
class RemotePathGroup:
    """Remote Path Group (MK-98RD9022-08 p. 32; MK-98RD9024-19 p. 45).
    
    Limits:
    - TC/UR: Max 64 Path Groups per system; max 8 paths per group; max 2 path groups per port.
    - GAD: Max 256 Path Groups per system; max 8 paths per group.
    """
    path_group_id: int                      # 0..63 for TC/UR; 0..255 for GAD
    remote_system_serial: int               # Target storage system serial number
    min_paths: int = 1                      # Minimum paths required (1..8)
    rio_mih_seconds: int = 15               # Remote I/O Missing Interrupt Handler (10..100s, default 15s)
    blocked_path_monitoring_seconds: int = 40 # Blocked path monitor (2..45s, default 40s)
    paths: Dict[str, RemotePath] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path_group_id": self.path_group_id,
            "remote_system_serial": self.remote_system_serial,
            "min_paths": self.min_paths,
            "rio_mih_seconds": self.rio_mih_seconds,
            "blocked_path_monitoring_seconds": self.blocked_path_monitoring_seconds,
            "paths": {k: v.to_dict() for k, v in self.paths.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RemotePathGroup":
        rpg = cls(
            path_group_id=data["path_group_id"],
            remote_system_serial=data["remote_system_serial"],
            min_paths=data.get("min_paths", 1),
            rio_mih_seconds=data.get("rio_mih_seconds", 15),
            blocked_path_monitoring_seconds=data.get("blocked_path_monitoring_seconds", 40),
        )
        if "paths" in data:
            for k, v in data["paths"].items():
                rpg.paths[k] = RemotePath.from_dict(v)
        return rpg


@dataclass
class RemoteSystem:
    """Registered remote replication partner storage system."""
    serial_number: int                      # e.g. 560002
    model: str = "VSP 5600"                 # Target partner model
    path_groups: Dict[int, RemotePathGroup] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "serial_number": self.serial_number,
            "model": self.model,
            "path_groups": {str(k): v.to_dict() for k, v in self.path_groups.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RemoteSystem":
        rs = cls(
            serial_number=data["serial_number"],
            model=data.get("model", "VSP 5600"),
        )
        if "path_groups" in data:
            for k, v in data["path_groups"].items():
                rs.path_groups[int(k)] = RemotePathGroup.from_dict(v)
        return rs


@dataclass
class ConsistencyGroup:
    """Consistency Group (CTG) across replication pairs.
    
    Documented Namespace Rules:
    - SI: 0..127
    - TI: 0..2047 (0..127 shared with SI; 128..2047 TI-specific)
    - TC: 0..255
    - UR: 0..255
    - GAD: 0..1023
    """
    ctg_id: int
    replication_type: ReplicationType
    pair_ids: List[str] = field(default_factory=list)
    group_name: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ctg_id": self.ctg_id,
            "replication_type": self.replication_type.value,
            "pair_ids": list(self.pair_ids),
            "group_name": self.group_name,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConsistencyGroup":
        return cls(
            ctg_id=data["ctg_id"],
            replication_type=ReplicationType(data["replication_type"]),
            pair_ids=list(data.get("pair_ids", [])),
            group_name=data.get("group_name", ""),
        )
