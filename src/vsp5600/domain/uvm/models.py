"""Universal Volume Manager (UVM) Domain Models.

Reference: Hitachi Virtual Storage Platform Hitachi Universal Volume Manager User Guide
(rd703312.pdf — Chapters 1, 2, 4, 5, 6 and Appendix D GUI Reference).

NOTE: External storage systems and volumes modeled here are SIMULATED representations
for training and workflow validation. No physical FC fabric I/O occurs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ExternalStorageStatus(str, Enum):
    """Documented External Storage / Volume / Path Group Statuses (rd703312.pdf p. D-4, D-8)."""
    NORMAL = "Normal"
    DISCONNECT = "Disconnect"
    CHECKING = "Checking"
    UNKNOWN = "Unknown"
    CACHE_DESTAGE = "Cache Destage"
    WARNING = "Warning"
    BLOCKADE = "Blockade"
    DESTAGE_FAILED = "Destage Failed"


class ExternalPathStatus(str, Enum):
    """Documented External Path Statuses (rd703312.pdf p. D-5)."""
    NORMAL = "Normal"
    DISCONNECT = "Disconnect"
    CHECKING = "Checking"
    UNKNOWN = "Unknown"
    WARNING = "Warning"
    BLOCKADE = "Blockade"


class ExternalPathMode(str, Enum):
    """Documented External System Path Modes (rd703312.pdf p. 2-13..2-16)."""
    SINGLE = "Single"
    MULTI = "Multi"
    APLB = "APLB"


class ExternalLoadBalanceMode(str, Enum):
    """Documented Load Balance Modes (rd703312.pdf p. 2-16, D-23)."""
    NORMAL_RR = "Normal Round-robin"
    EXTENDED_RR = "Extended Round-robin"
    DISABLE = "Disable"


class VolumeMigrationStatus(str, Enum):
    """Volume Migration Task Lifecycle Statuses."""
    PENDING = "Pending"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"
    FAILED = "Failed"


@dataclass
class VolumeMigrationTask:
    """Tracks an external-to-internal volume migration task within the simulator."""
    task_id: str
    source_ldev_id: int
    source_mapping_id: str
    source_ext_vol_id: str
    source_external_system_id: str
    source_external_system_name: str
    dest_ldev_id: int
    dest_pool_id: Optional[int]
    dest_pool_name: str
    dest_parity_group_id: Optional[str]
    capacity_bytes: int
    status: VolumeMigrationStatus = VolumeMigrationStatus.PENDING
    progress_pct: int = 0
    start_time: float = 0.0
    completion_time: Optional[float] = None
    result_summary: str = ""
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "source_ldev_id": self.source_ldev_id,
            "source_ldev_hex": f"{(self.source_ldev_id >> 8) & 0xFF:02X}:{self.source_ldev_id & 0xFF:02X}",
            "source_mapping_id": self.source_mapping_id,
            "source_ext_vol_id": self.source_ext_vol_id,
            "source_external_system_id": self.source_external_system_id,
            "source_external_system_name": self.source_external_system_name,
            "dest_ldev_id": self.dest_ldev_id,
            "dest_ldev_hex": f"{(self.dest_ldev_id >> 8) & 0xFF:02X}:{self.dest_ldev_id & 0xFF:02X}",
            "dest_pool_id": self.dest_pool_id,
            "dest_pool_name": self.dest_pool_name,
            "dest_parity_group_id": self.dest_parity_group_id,
            "capacity_bytes": self.capacity_bytes,
            "status": self.status.value,
            "progress_pct": self.progress_pct,
            "start_time": self.start_time,
            "completion_time": self.completion_time,
            "result_summary": self.result_summary,
            "error_message": self.error_message,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VolumeMigrationTask":
        return cls(
            task_id=data["task_id"],
            source_ldev_id=int(data["source_ldev_id"]),
            source_mapping_id=data.get("source_mapping_id", ""),
            source_ext_vol_id=data.get("source_ext_vol_id", ""),
            source_external_system_id=data.get("source_external_system_id", ""),
            source_external_system_name=data.get("source_external_system_name", ""),
            dest_ldev_id=int(data["dest_ldev_id"]),
            dest_pool_id=data.get("dest_pool_id"),
            dest_pool_name=data.get("dest_pool_name", ""),
            dest_parity_group_id=data.get("dest_parity_group_id"),
            capacity_bytes=int(data.get("capacity_bytes", 0)),
            status=VolumeMigrationStatus(data.get("status", VolumeMigrationStatus.PENDING.value)),
            progress_pct=int(data.get("progress_pct", 0)),
            start_time=float(data.get("start_time", 0.0)),
            completion_time=float(data["completion_time"]) if data.get("completion_time") is not None else None,
            result_summary=data.get("result_summary", ""),
            error_message=data.get("error_message"),
        )


@dataclass
class ExternalTargetPort:
    """Simulated target port exposed by an external storage system."""
    port_id: str
    wwn: str
    speed_gbps: int = 16
    discovered: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExternalTargetPort":
        return cls(
            port_id=data["port_id"],
            wwn=data["wwn"],
            speed_gbps=int(data.get("speed_gbps", 16)),
            discovered=bool(data.get("discovered", False)),
        )


@dataclass
class ExternalStorageSystem:
    """External storage array registered in the simulator UVM catalog."""
    system_id: str
    vendor: str
    model: str
    serial_number: str
    path_mode: ExternalPathMode = ExternalPathMode.MULTI
    status: ExternalStorageStatus = ExternalStorageStatus.NORMAL
    target_ports: List[ExternalTargetPort] = field(default_factory=list)
    is_generic: bool = False

    @property
    def display_name(self) -> str:
        return f"{self.vendor} / {self.model} / {self.serial_number}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "system_id": self.system_id,
            "vendor": self.vendor,
            "model": self.model,
            "serial_number": self.serial_number,
            "display_name": self.display_name,
            "path_mode": self.path_mode.value,
            "status": self.status.value,
            "target_ports": [p.to_dict() for p in self.target_ports],
            "is_generic": self.is_generic,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExternalStorageSystem":
        return cls(
            system_id=data["system_id"],
            vendor=data.get("vendor", "HITACHI"),
            model=data.get("model", "VSP"),
            serial_number=str(data.get("serial_number", "00000")),
            path_mode=ExternalPathMode(data.get("path_mode", "Multi")),
            status=ExternalStorageStatus(data.get("status", "Normal")),
            target_ports=[ExternalTargetPort.from_dict(p) for p in data.get("target_ports", [])],
            is_generic=bool(data.get("is_generic", False)),
        )


@dataclass
class ExternalPath:
    """Physical/logical path from local VSP External port to external target port WWN."""
    path_id: str
    local_port_id: str
    external_system_id: str
    external_wwn: str
    priority: int = 1
    status: ExternalPathStatus = ExternalPathStatus.NORMAL
    q_depth: int = 8                        # Documented default 8, range 2..128 (p. 5-8, D-5)
    io_timeout_sec: int = 15                # Documented default 15s, range 5..240 (p. 5-8, D-5)
    path_blockade_watch_sec: int = 10       # Documented default 10s, range 5..180 (p. 5-8, D-5)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path_id": self.path_id,
            "local_port_id": self.local_port_id,
            "external_system_id": self.external_system_id,
            "external_wwn": self.external_wwn,
            "priority": self.priority,
            "status": self.status.value,
            "q_depth": self.q_depth,
            "io_timeout_sec": self.io_timeout_sec,
            "path_blockade_watch_sec": self.path_blockade_watch_sec,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExternalPath":
        return cls(
            path_id=data["path_id"],
            local_port_id=data["local_port_id"],
            external_system_id=data["external_system_id"],
            external_wwn=data["external_wwn"],
            priority=int(data.get("priority", 1)),
            status=ExternalPathStatus(data.get("status", "Normal")),
            q_depth=int(data.get("q_depth", 8)),
            io_timeout_sec=int(data.get("io_timeout_sec", 15)),
            path_blockade_watch_sec=int(data.get("path_blockade_watch_sec", 10)),
        )


@dataclass
class ExternalPathGroup:
    """External Path Group combining prioritized paths to an external storage system (p. 4-7)."""
    path_group_id: int                      # 0..63231
    name: str
    external_system_id: str
    paths: List[ExternalPath] = field(default_factory=list)
    status: ExternalStorageStatus = ExternalStorageStatus.NORMAL

    def to_dict(self) -> Dict[str, Any]:
        top = sorted(self.paths, key=lambda p: p.priority)[0] if self.paths else None
        return {
            "path_group_id": self.path_group_id,
            "name": self.name,
            "external_system_id": self.external_system_id,
            "paths": [p.to_dict() for p in sorted(self.paths, key=lambda p: p.priority)],
            "status": self.status.value,
            "top_path": f"{top.local_port_id} -> {top.external_wwn}" if top else None,
            "path_count": len(self.paths),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExternalPathGroup":
        return cls(
            path_group_id=int(data["path_group_id"]),
            name=data.get("name", f"EPathGroup{data['path_group_id']}"),
            external_system_id=data["external_system_id"],
            paths=[ExternalPath.from_dict(p) for p in data.get("paths", [])],
            status=ExternalStorageStatus(data.get("status", "Normal")),
        )


@dataclass
class ExternalVolumeSource:
    """Discovered LUN exposed by an external storage system (available for UVM mapping)."""
    ext_vol_id: str
    external_system_id: str
    lun_id: int
    name: str
    capacity_bytes: int
    wwn: str
    is_mapped: bool = False
    mapped_ldev_id: Optional[int] = None
    is_command_device: bool = False
    is_management_lu: bool = False

    @property
    def capacity_blocks(self) -> int:
        return self.capacity_bytes // 512

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ext_vol_id": self.ext_vol_id,
            "external_system_id": self.external_system_id,
            "lun_id": self.lun_id,
            "name": self.name,
            "capacity_bytes": self.capacity_bytes,
            "capacity_blocks": self.capacity_blocks,
            "wwn": self.wwn,
            "is_mapped": self.is_mapped,
            "mapped_ldev_id": self.mapped_ldev_id,
            "is_command_device": self.is_command_device,
            "is_management_lu": self.is_management_lu,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExternalVolumeSource":
        return cls(
            ext_vol_id=data["ext_vol_id"],
            external_system_id=data["external_system_id"],
            lun_id=int(data.get("lun_id", 0)),
            name=data.get("name", ""),
            capacity_bytes=int(data.get("capacity_bytes", 0)),
            wwn=data.get("wwn", ""),
            is_mapped=bool(data.get("is_mapped", False)),
            mapped_ldev_id=data.get("mapped_ldev_id"),
            is_command_device=bool(data.get("is_command_device", False)),
            is_management_lu=bool(data.get("is_management_lu", False)),
        )


@dataclass
class ExternalMappingPolicies:
    """Default External Volume Mapping Policies (rd703312.pdf p. 5-2..5-3, D-23)."""
    allow_simultaneous_ldev_creation: bool = True
    use_external_system_config: bool = True
    base_emulation_type: str = "OPEN-V"
    num_ldevs_per_ext_vol: int = 1
    clpr_id: int = 0
    cache_mode_enabled: bool = False        # Default Disable (Synchronous write) per p. 5-2
    inflow_control_enabled: bool = False    # Default Disable per p. 5-3
    load_balance_mode: ExternalLoadBalanceMode = ExternalLoadBalanceMode.NORMAL_RR
    mp_blade: str = "Auto"                  # Auto or MPB0..MPB7

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allow_simultaneous_ldev_creation": self.allow_simultaneous_ldev_creation,
            "use_external_system_config": self.use_external_system_config,
            "base_emulation_type": self.base_emulation_type,
            "num_ldevs_per_ext_vol": self.num_ldevs_per_ext_vol,
            "clpr_id": self.clpr_id,
            "cache_mode_enabled": self.cache_mode_enabled,
            "inflow_control_enabled": self.inflow_control_enabled,
            "load_balance_mode": self.load_balance_mode.value,
            "mp_blade": self.mp_blade,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExternalMappingPolicies":
        return cls(
            allow_simultaneous_ldev_creation=bool(data.get("allow_simultaneous_ldev_creation", True)),
            use_external_system_config=bool(data.get("use_external_system_config", True)),
            base_emulation_type=data.get("base_emulation_type", "OPEN-V"),
            num_ldevs_per_ext_vol=int(data.get("num_ldevs_per_ext_vol", 1)),
            clpr_id=int(data.get("clpr_id", 0)),
            cache_mode_enabled=bool(data.get("cache_mode_enabled", False)),
            inflow_control_enabled=bool(data.get("inflow_control_enabled", False)),
            load_balance_mode=ExternalLoadBalanceMode(
                data.get("load_balance_mode", ExternalLoadBalanceMode.NORMAL_RR.value)
            ),
            mp_blade=data.get("mp_blade", "Auto"),
        )


@dataclass
class MappedExternalVolume:
    """An external volume mapped into the local VSP simulator as an internal LDEV."""
    mapping_id: str
    exg_id: str                             # External Volume Group ID e.g. "1-1"
    ext_vol_id: str
    external_system_id: str
    path_group_id: int
    ldev_id: Optional[int]
    emulation_type: str = "OPEN-V"
    capacity_bytes: int = 0
    clpr_id: int = 0
    cache_mode_enabled: bool = False
    inflow_control_enabled: bool = False
    load_balance_mode: ExternalLoadBalanceMode = ExternalLoadBalanceMode.NORMAL_RR
    mp_blade: str = "Auto"
    path_mode: ExternalPathMode = ExternalPathMode.MULTI
    status: ExternalStorageStatus = ExternalStorageStatus.NORMAL
    is_command_device: bool = False
    write_mode_summary: str = "Synchronous (Cache Mode Disabled)"
    mapped_at: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mapping_id": self.mapping_id,
            "exg_id": self.exg_id,
            "ext_vol_id": self.ext_vol_id,
            "external_system_id": self.external_system_id,
            "path_group_id": self.path_group_id,
            "ldev_id": self.ldev_id,
            "emulation_type": self.emulation_type,
            "capacity_bytes": self.capacity_bytes,
            "capacity_blocks": self.capacity_bytes // 512,
            "clpr_id": self.clpr_id,
            "cache_mode_enabled": self.cache_mode_enabled,
            "inflow_control_enabled": self.inflow_control_enabled,
            "load_balance_mode": self.load_balance_mode.value,
            "mp_blade": self.mp_blade,
            "path_mode": self.path_mode.value,
            "status": self.status.value,
            "is_command_device": self.is_command_device,
            "write_mode_summary": (
                "Asynchronous (Cache Mode Enabled — simulated destage)"
                if self.cache_mode_enabled
                else "Synchronous (Cache Mode Disabled — safest default)"
            ),
            "mapped_at": self.mapped_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MappedExternalVolume":
        return cls(
            mapping_id=data["mapping_id"],
            exg_id=data.get("exg_id", "1-1"),
            ext_vol_id=data["ext_vol_id"],
            external_system_id=data["external_system_id"],
            path_group_id=int(data.get("path_group_id", 0)),
            ldev_id=data.get("ldev_id"),
            emulation_type=data.get("emulation_type", "OPEN-V"),
            capacity_bytes=int(data.get("capacity_bytes", 0)),
            clpr_id=int(data.get("clpr_id", 0)),
            cache_mode_enabled=bool(data.get("cache_mode_enabled", False)),
            inflow_control_enabled=bool(data.get("inflow_control_enabled", False)),
            load_balance_mode=ExternalLoadBalanceMode(
                data.get("load_balance_mode", ExternalLoadBalanceMode.NORMAL_RR.value)
            ),
            mp_blade=data.get("mp_blade", "Auto"),
            path_mode=ExternalPathMode(data.get("path_mode", "Multi")),
            status=ExternalStorageStatus(data.get("status", "Normal")),
            is_command_device=bool(data.get("is_command_device", False)),
            mapped_at=float(data.get("mapped_at", 0.0)),
        )


@dataclass
class UvmTopology:
    """Authoritative UVM Store attached to CanonicalStateTree."""
    systems: Dict[str, ExternalStorageSystem] = field(default_factory=dict)
    path_groups: Dict[int, ExternalPathGroup] = field(default_factory=dict)
    discovered_volumes: Dict[str, ExternalVolumeSource] = field(default_factory=dict)
    mapped_volumes: Dict[str, MappedExternalVolume] = field(default_factory=dict)
    default_policies: ExternalMappingPolicies = field(default_factory=ExternalMappingPolicies)
    migrations: Dict[str, VolumeMigrationTask] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "systems": {k: v.to_dict() for k, v in self.systems.items()},
            "path_groups": {str(k): v.to_dict() for k, v in self.path_groups.items()},
            "discovered_volumes": {k: v.to_dict() for k, v in self.discovered_volumes.items()},
            "mapped_volumes": {k: v.to_dict() for k, v in self.mapped_volumes.items()},
            "default_policies": self.default_policies.to_dict(),
            "migrations": {k: v.to_dict() for k, v in self.migrations.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UvmTopology":
        uvm = cls()
        for k, v in data.get("systems", {}).items():
            uvm.systems[k] = ExternalStorageSystem.from_dict(v)
        for k, v in data.get("path_groups", {}).items():
            uvm.path_groups[int(k)] = ExternalPathGroup.from_dict(v)
        for k, v in data.get("discovered_volumes", {}).items():
            uvm.discovered_volumes[k] = ExternalVolumeSource.from_dict(v)
        for k, v in data.get("mapped_volumes", {}).items():
            uvm.mapped_volumes[k] = MappedExternalVolume.from_dict(v)
        if "default_policies" in data:
            uvm.default_policies = ExternalMappingPolicies.from_dict(data["default_policies"])
        for k, v in data.get("migrations", {}).items():
            uvm.migrations[k] = VolumeMigrationTask.from_dict(v)
        return uvm

    @classmethod
    def create_default(cls) -> "UvmTopology":
        """Seeds simulated external storage targets available for UVM discovery & mapping."""
        uvm = cls()
        sys1 = ExternalStorageSystem(
            system_id="EXT-VSP-01",
            vendor="HITACHI",
            model="VSP",
            serial_number="64535",
            path_mode=ExternalPathMode.MULTI,
            status=ExternalStorageStatus.NORMAL,
            target_ports=[
                ExternalTargetPort(port_id="CL1-A", wwn="50060E8005010205", speed_gbps=16, discovered=False),
                ExternalTargetPort(port_id="CL2-A", wwn="50060E8005010206", speed_gbps=16, discovered=False),
            ],
        )
        sys2 = ExternalStorageSystem(
            system_id="EXT-AMS-02",
            vendor="HITACHI",
            model="AMS",
            serial_number="83001",
            path_mode=ExternalPathMode.SINGLE,
            status=ExternalStorageStatus.NORMAL,
            target_ports=[
                ExternalTargetPort(port_id="0A", wwn="50060E801002010A", speed_gbps=8, discovered=False),
                ExternalTargetPort(port_id="1A", wwn="50060E801002011A", speed_gbps=8, discovered=False),
            ],
        )
        uvm.systems[sys1.system_id] = sys1
        uvm.systems[sys2.system_id] = sys2

        GB = 1024 * 1024 * 1024
        vols = [
            ExternalVolumeSource("EXTVOL-01", "EXT-VSP-01", 0, "SIM_EXT_DATA_01", 100 * GB, "60060E800501020500000001"),
            ExternalVolumeSource("EXTVOL-02", "EXT-VSP-01", 1, "SIM_EXT_DATA_02", 200 * GB, "60060E800501020500000002"),
            ExternalVolumeSource("EXTVOL-03", "EXT-VSP-01", 2, "SIM_EXT_CMD_01", 1 * GB, "60060E800501020500000003", is_command_device=True),
            ExternalVolumeSource("EXTVOL-04", "EXT-AMS-02", 0, "SIM_AMS_ARCHIVE_01", 500 * GB, "60060E801002010A00000001"),
            ExternalVolumeSource("EXTVOL-05", "EXT-AMS-02", 1, "SIM_AMS_MGMT_LU", 10 * GB, "60060E801002010A00000002", is_management_lu=True),
        ]
        for v in vols:
            uvm.discovered_volumes[v.ext_vol_id] = v

        return uvm
