"""Host Simulator & Logical Path Domain Models.

Represents host-side storage visibility, multi-pathing state, and path fault simulation.
"""

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from vsp5600.domain.connectivity.models import PathState


class MultipathAggregateState(str, Enum):
    """Simulator-derived aggregate multi-path health states."""
    FULLY_AVAILABLE = "FULLY_AVAILABLE"    # All configured paths are healthy and active
    DEGRADED = "DEGRADED"                  # At least one path failed/blocked, but at least one active path remains
    UNAVAILABLE = "UNAVAILABLE"            # All paths failed or blocked; device inaccessible to host


@dataclass
class LogicalPath:
    """Logical I/O path from a host initiator to a mapped LDEV via an array port."""
    path_id: str                            # e.g. "H1:CL1-A:HG0:LUN0:LDEV0001"
    host_id: str
    initiator_id: str                       # Host WWPN / IQN
    port_id: str                            # Array Port ID e.g. "CL1-A"
    host_group_id: int
    ldev_id: int
    lun_id: int
    state: PathState = PathState.AVAILABLE
    alua_state: str = "Active/Optimized"    # "Active/Optimized", "Active/NonOptimized", "Standby"
    failure_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path_id": self.path_id,
            "host_id": self.host_id,
            "initiator_id": self.initiator_id,
            "port_id": self.port_id,
            "host_group_id": self.host_group_id,
            "ldev_id": self.ldev_id,
            "lun_id": self.lun_id,
            "state": self.state.value,
            "alua_state": self.alua_state,
            "failure_reason": self.failure_reason,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LogicalPath":
        return cls(
            path_id=data["path_id"],
            host_id=data["host_id"],
            initiator_id=data["initiator_id"],
            port_id=data["port_id"],
            host_group_id=data["host_group_id"],
            ldev_id=data["ldev_id"],
            lun_id=data["lun_id"],
            state=PathState(data.get("state", "AVAILABLE")),
            alua_state=data.get("alua_state", "Active/Optimized"),
            failure_reason=data.get("failure_reason"),
        )


@dataclass
class HostVisibleDevice:
    """Derived representation of a storage volume as discovered by a host."""
    host_id: str
    ldev_id: int
    lun_id: int
    size_bytes: int
    emulation_type: str = "OPEN-V"
    multipath_state: MultipathAggregateState = MultipathAggregateState.FULLY_AVAILABLE
    total_path_count: int = 1
    active_path_count: int = 1
    paths: List[LogicalPath] = field(default_factory=list)

    @property
    def is_accessible(self) -> bool:
        """Returns True if the host has at least one operational path to this LDEV."""
        return self.active_path_count > 0


@dataclass
class Host:
    """Host consumer entity in the simulation."""
    host_id: str                            # e.g. "HOST_SRV01"
    name: str = ""
    os_profile: str = "Linux"               # "Linux", "Windows", "VMware", "AIX", "Solaris"
    initiator_ids: List[str] = field(default_factory=list)  # Associated WWPNs / IQNs

    def to_dict(self) -> Dict[str, Any]:
        return {
            "host_id": self.host_id,
            "name": self.name,
            "os_profile": self.os_profile,
            "initiator_ids": list(self.initiator_ids),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Host":
        return cls(
            host_id=data["host_id"],
            name=data.get("name", ""),
            os_profile=data.get("os_profile", "Linux"),
            initiator_ids=list(data.get("initiator_ids", [])),
        )


@dataclass
class HostEnvironment:
    """Authoritative Host Simulator & Path Substrate Store in Canonical State."""
    hosts: Dict[str, Host] = field(default_factory=dict)
    paths: Dict[str, LogicalPath] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hosts": {k: v.to_dict() for k, v in self.hosts.items()},
            "paths": {k: v.to_dict() for k, v in self.paths.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HostEnvironment":
        he = cls()
        if "hosts" in data:
            for k, v in data["hosts"].items():
                he.hosts[k] = Host.from_dict(v)
        if "paths" in data:
            for k, v in data["paths"].items():
                he.paths[k] = LogicalPath.from_dict(v)
        return he

    @classmethod
    def create_default(cls) -> "HostEnvironment":
        """Creates default host environment."""
        he = cls()
        h1 = Host(host_id="HOST_01", name="Primary DB Host", os_profile="Linux", initiator_ids=["100000109B000001", "100000109B000002"])
        he.hosts[h1.host_id] = h1
        return he
