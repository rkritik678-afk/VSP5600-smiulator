"""Hardware Domain Models for Hitachi VSP 5600 / VSP 5600H.

Authoritative source: Virtual Storage Platform 5000 Series Hardware Guide (MK-98RD9013-10).
"""

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class SystemModelType(str, Enum):
    """VSP 5000 Series System Model types."""
    VSP_5600 = "VSP 5600"      # All-Flash / Hybrid Flagship
    VSP_5600H = "VSP 5600H"    # Hybrid model with HDD support
    VSP_5200 = "VSP 5200"      # Entry Enterprise
    VSP_5200H = "VSP 5200H"    # Entry Enterprise Hybrid


class HardwareStatus(str, Enum):
    """Physical component health status."""
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    DEGRADED = "DEGRADED"
    BLOCKED = "BLOCKED"
    REPLACING = "REPLACING"
    UNINSTALLED = "UNINSTALLED"


class DriveFamily(str, Enum):
    """Backend Drive family types supported on VSP 5600/5600H."""
    NVME_SSD = "NVMe-SSD"             # Direct NVMe Flash Drives
    SAS_SSD = "SAS-SSD"               # Serial Attached SCSI SSD
    FMD_DC2 = "FMD-DC2"               # Flash Module Drive with Hardware Compression
    SAS_HDD_10K = "SAS-10K"           # 2.5-inch 10K RPM Enterprise HDD
    SAS_HDD_7K2 = "SAS-7.2K"          # 3.5-inch 7.2K RPM Nearline HDD


class DriveBoxType(str, Enum):
    """Documented Drive Box / Chassis types (MK-98RD9013-10 p. 24)."""
    NBX = "NBX"     # NVMe Drive Box (2U, 24 NVMe SSDs)
    FBX = "FBX"     # Flash Module Drive Box (2U, 12 FMDs)
    SBX = "SBX"     # Small Form Factor SFF Drive Box (2U, 24 SAS drives)
    UBX = "UBX"     # Large Form Factor LFF Drive Box (4U, 60 SAS HDDs)


@dataclass
class ControllerNode:
    """Microprocessor (MP) Blade / Controller Node component."""
    node_id: int                            # 0 to 7 (up to 8 nodes / 4 node-pairs)
    node_pair_id: int                       # 0 to 3
    mp_core_count: int = 16                 # Documented MP cores per node
    status: HardwareStatus = HardwareStatus.NORMAL
    is_active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_pair_id": self.node_pair_id,
            "mp_core_count": self.mp_core_count,
            "status": self.status.value,
            "is_active": self.is_active,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ControllerNode":
        return cls(
            node_id=data["node_id"],
            node_pair_id=data["node_pair_id"],
            mp_core_count=data.get("mp_core_count", 16),
            status=HardwareStatus(data.get("status", "NORMAL")),
            is_active=data.get("is_active", True),
        )


@dataclass
class NodePair:
    """Controller Node-Pair (Active-Active redundant MP controllers)."""
    pair_id: int                            # 0 to 3
    nodes: List[int] = field(default_factory=list)  # Node IDs [0, 1]
    status: HardwareStatus = HardwareStatus.NORMAL

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pair_id": self.pair_id,
            "nodes": list(self.nodes),
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NodePair":
        return cls(
            pair_id=data["pair_id"],
            nodes=list(data.get("nodes", [])),
            status=HardwareStatus(data.get("status", "NORMAL")),
        )


@dataclass
class PhysicalDrive:
    """Physical Drive component installed in a Drive Box."""
    drive_id: str                           # e.g. "DKU-0-0" to "DKU-x-y"
    family: DriveFamily
    capacity_bytes: int                     # e.g. 1.92 TB, 3.84 TB, 7.68 TB, 15.36 TB, 30.72 TB
    box_id: str                             # ID of containing DriveBox
    slot_number: int                        # 0 to 23 (or 0 to 59 for UBX)
    node_pair_id: int = 0                   # Primary managing node-pair
    status: HardwareStatus = HardwareStatus.NORMAL
    is_spare: bool = False                  # Dedicated or dynamic spare drive
    parity_group_id: Optional[str] = None   # Assigned Parity Group e.g. "1-1"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "drive_id": self.drive_id,
            "family": self.family.value,
            "capacity_bytes": self.capacity_bytes,
            "box_id": self.box_id,
            "slot_number": self.slot_number,
            "node_pair_id": self.node_pair_id,
            "status": self.status.value,
            "is_spare": self.is_spare,
            "parity_group_id": self.parity_group_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PhysicalDrive":
        return cls(
            drive_id=data["drive_id"],
            family=DriveFamily(data["family"]),
            capacity_bytes=data["capacity_bytes"],
            box_id=data["box_id"],
            slot_number=data["slot_number"],
            node_pair_id=data.get("node_pair_id", 0),
            status=HardwareStatus(data.get("status", "NORMAL")),
            is_spare=data.get("is_spare", False),
            parity_group_id=data.get("parity_group_id"),
        )


@dataclass
class DriveBox:
    """Physical Drive Enclosure / Drive Chassis."""
    box_id: str                             # e.g. "DB-01"
    box_type: DriveBoxType
    max_slots: int                          # 24 (NBX, SBX), 12 (FBX), 60 (UBX)
    installed_drives: List[str] = field(default_factory=list)  # drive_ids
    status: HardwareStatus = HardwareStatus.NORMAL

    def to_dict(self) -> Dict[str, Any]:
        return {
            "box_id": self.box_id,
            "box_type": self.box_type.value,
            "max_slots": self.max_slots,
            "installed_drives": list(self.installed_drives),
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DriveBox":
        return cls(
            box_id=data["box_id"],
            box_type=DriveBoxType(data["box_type"]),
            max_slots=data["max_slots"],
            installed_drives=list(data.get("installed_drives", [])),
            status=HardwareStatus(data.get("status", "NORMAL")),
        )


@dataclass
class ControllerChassis:
    """Controller Chassis (R-DKC / DKC) housing nodes, cache, and shared memory."""
    chassis_id: str = "DKC-0"
    model: str = "R-DKC"
    node_pairs: List[int] = field(default_factory=list)
    cache_capacity_gb: int = 2048           # VSP 5600 scalable up to 6TB / 12TB
    shared_memory_gb: int = 128
    power_redundancy: bool = True           # Dual power supplies
    cooling_redundancy: bool = True         # Dual fans
    status: HardwareStatus = HardwareStatus.NORMAL

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chassis_id": self.chassis_id,
            "model": self.model,
            "node_pairs": list(self.node_pairs),
            "cache_capacity_gb": self.cache_capacity_gb,
            "shared_memory_gb": self.shared_memory_gb,
            "power_redundancy": self.power_redundancy,
            "cooling_redundancy": self.cooling_redundancy,
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ControllerChassis":
        return cls(
            chassis_id=data.get("chassis_id", "DKC-0"),
            model=data.get("model", "R-DKC"),
            node_pairs=list(data.get("node_pairs", [])),
            cache_capacity_gb=data.get("cache_capacity_gb", 2048),
            shared_memory_gb=data.get("shared_memory_gb", 128),
            power_redundancy=data.get("power_redundancy", True),
            cooling_redundancy=data.get("cooling_redundancy", True),
            status=HardwareStatus(data.get("status", "NORMAL")),
        )


@dataclass
class HardwareTopology:
    """Authoritative Hardware Substrate Store in Canonical State."""
    chassis: ControllerChassis = field(default_factory=ControllerChassis)
    nodes: Dict[int, ControllerNode] = field(default_factory=dict)
    node_pairs: Dict[int, NodePair] = field(default_factory=dict)
    drive_boxes: Dict[str, DriveBox] = field(default_factory=dict)
    drives: Dict[str, PhysicalDrive] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chassis": self.chassis.to_dict(),
            "nodes": {str(k): v.to_dict() for k, v in self.nodes.items()},
            "node_pairs": {str(k): v.to_dict() for k, v in self.node_pairs.items()},
            "drive_boxes": {k: v.to_dict() for k, v in self.drive_boxes.items()},
            "drives": {k: v.to_dict() for k, v in self.drives.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HardwareTopology":
        ht = cls()
        if "chassis" in data:
            ht.chassis = ControllerChassis.from_dict(data["chassis"])
        if "nodes" in data:
            for k, v in data["nodes"].items():
                ht.nodes[int(k)] = ControllerNode.from_dict(v)
        if "node_pairs" in data:
            for k, v in data["node_pairs"].items():
                ht.node_pairs[int(k)] = NodePair.from_dict(v)
        if "drive_boxes" in data:
            for k, v in data["drive_boxes"].items():
                ht.drive_boxes[k] = DriveBox.from_dict(v)
        if "drives" in data:
            for k, v in data["drives"].items():
                ht.drives[k] = PhysicalDrive.from_dict(v)
        return ht

    @classmethod
    def create_default(cls, system_model: SystemModelType = SystemModelType.VSP_5600) -> "HardwareTopology":
        """Builds a verified default hardware layout for VSP 5600 (4 nodes / 2 node-pairs, 2 NBX boxes, 48 NVMe SSDs)."""
        topology = cls()
        topology.chassis = ControllerChassis(
            chassis_id="DKC-0",
            model="R-DKC",
            node_pairs=[0, 1],
            cache_capacity_gb=2048,
            shared_memory_gb=128
        )

        # 4 Controller Nodes in 2 Node Pairs
        for pair_id in range(2):
            node_a = pair_id * 2
            node_b = pair_id * 2 + 1
            topology.nodes[node_a] = ControllerNode(node_id=node_a, node_pair_id=pair_id)
            topology.nodes[node_b] = ControllerNode(node_id=node_b, node_pair_id=pair_id)
            topology.node_pairs[pair_id] = NodePair(pair_id=pair_id, nodes=[node_a, node_b])

        # 2 NVMe Drive Boxes (NBX), 24 drives each = 48 NVMe SSDs (3.84 TB each)
        drive_capacity = int(3.84 * 1000 * 1000 * 1000 * 1000)  # 3.84 TB raw
        for box_idx in range(2):
            box_id = f"NBX-{box_idx:02d}"
            box = DriveBox(box_id=box_id, box_type=DriveBoxType.NBX, max_slots=24)
            for slot in range(24):
                drive_id = f"DRV-{box_idx:02d}-{slot:02d}"
                drive = PhysicalDrive(
                    drive_id=drive_id,
                    family=DriveFamily.NVME_SSD,
                    capacity_bytes=drive_capacity,
                    box_id=box_id,
                    slot_number=slot,
                    node_pair_id=box_idx % 2,
                    is_spare=(slot >= 22)  # 2 spares per box
                )
                topology.drives[drive_id] = drive
                box.installed_drives.append(drive_id)
            topology.drive_boxes[box_id] = box

        return topology
