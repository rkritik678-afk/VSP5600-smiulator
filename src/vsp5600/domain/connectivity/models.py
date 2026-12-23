"""Connectivity Domain Models for Hitachi VSP 5600 / VSP 5600H.

Authoritative sources:
- Provisioning Guide for Open Systems for VSP 5000 Series (MK-98RD9015-13 p. 110-145)
- Hardware Guide for VSP 5000 Series (MK-98RD9013-10 p. 28-34)
- Block Storage REST API Reference (MK-26VSP1B027-04)
- CCI Command Reference (MK-90RD7009-76)
"""

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set


class PortProtocol(str, Enum):
    """Front-end channel adapter protocol types."""
    FIBRE_CHANNEL = "FC"         # Standard Fibre Channel (Fibre)
    ISCSI = "iSCSI"              # 10GbE / 25GbE iSCSI
    NVME_OF = "NVMe-oF"          # NVMe over Fabrics (FC-NVMe)


class PortSpeed(str, Enum):
    """Documented Port transmission speeds (MK-98RD9013-10 p. 30)."""
    SPEED_4G = "4G"
    SPEED_8G = "8G"
    SPEED_16G = "16G"
    SPEED_32G = "32G"
    SPEED_10G_ETH = "10G"
    SPEED_25G_ETH = "25G"
    SPEED_AUTO = "Auto"


class PortState(str, Enum):
    """Front-end Port operational status."""
    NORMAL = "NORMAL"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    UNINSTALLED = "UNINSTALLED"


class PathState(str, Enum):
    """Documented logical path operational states."""
    AVAILABLE = "AVAILABLE"          # Active, host I/O path operational
    UNAVAILABLE = "UNAVAILABLE"      # Path configured but offline / port down
    BLOCKED = "BLOCKED"              # Administratively disabled
    FAILED = "FAILED"                # Link fault / simulated failure


class HostMode(str, Enum):
    """Documented Host Modes for Open Systems (MK-98RD9015-13 p. 115)."""
    MODE_00_STANDARD = "00"          # Standard Open Systems / Windows / Generic
    MODE_01_SOLARIS = "01"           # Oracle Solaris
    MODE_03_AIX = "03"               # IBM AIX
    MODE_05_TRU64 = "05"             # HP Tru64 UNIX
    MODE_07_HP_UX = "07"             # HP-UX
    MODE_09_LINUX = "09"             # Linux / Red Hat / SUSE / Oracle Linux
    MODE_0A_OVMS = "0A"              # OpenVMS
    MODE_0C_VMWARE = "0C"            # VMware ESXi / vSphere
    MODE_0F_WINDOWS = "0F"           # Microsoft Windows Server
    MODE_21_HYPER_V = "21"           # Microsoft Hyper-V
    MODE_2C_LINUX_NVME = "2C"        # Linux NVMe-oF Target Host Mode


class PortAttribute(str, Enum):
    """Documented FC Port Attributes (Storage Navigator / UVM Guide p. 4-2..4-4)."""
    TARGET = "Target"
    INITIATOR = "Initiator"
    RCU_TARGET = "RCU Target"
    EXTERNAL = "External"
    BIDIRECTIONAL = "Bidirectional"


class PortConnectionType(str, Enum):
    """Documented FC Connection Topology (Edit Ports dialog)."""
    P_TO_P = "P-to-P"
    FC_AL = "FC-AL"


@dataclass
class FrontEndPort:
    """Canonical Front-End Channel Adapter (CHB) Port."""
    port_id: str                            # e.g. "CL1-A", "CL2-A", "CL1-B", "CL2-B"
    protocol: PortProtocol = PortProtocol.FIBRE_CHANNEL
    speed: PortSpeed = PortSpeed.SPEED_32G
    state: PortState = PortState.NORMAL
    wwn: str = ""                           # Port WWPN (e.g. "50060E8012345600")
    ip_address: Optional[str] = None        # For iSCSI ports (e.g. "192.168.1.10")
    tcp_port: int = 3260                    # Standard iSCSI port
    node_id: int = 0                        # Managing MP Blade node
    clpr_id: int = 0
    alua_enabled: bool = True
    port_attribute: PortAttribute = PortAttribute.TARGET
    port_security_enabled: bool = True
    fabric_mode: bool = True
    connection_type: PortConnectionType = PortConnectionType.P_TO_P
    host_group_ids: List[int] = field(default_factory=list)  # Max 255 host groups (0..254)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "port_id": self.port_id,
            "protocol": self.protocol.value,
            "speed": self.speed.value,
            "state": self.state.value,
            "wwn": self.wwn,
            "ip_address": self.ip_address,
            "tcp_port": self.tcp_port,
            "node_id": self.node_id,
            "clpr_id": self.clpr_id,
            "alua_enabled": self.alua_enabled,
            "port_attribute": self.port_attribute.value,
            "port_security_enabled": self.port_security_enabled,
            "fabric_mode": self.fabric_mode,
            "connection_type": self.connection_type.value,
            "host_group_ids": list(self.host_group_ids),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FrontEndPort":
        raw_attr = data.get("port_attribute", PortAttribute.TARGET.value)
        try:
            port_attr = PortAttribute(raw_attr)
        except ValueError:
            port_attr = PortAttribute.TARGET
        raw_conn = data.get("connection_type", PortConnectionType.P_TO_P.value)
        try:
            conn_type = PortConnectionType(raw_conn)
        except ValueError:
            conn_type = PortConnectionType.P_TO_P
        return cls(
            port_id=data["port_id"],
            protocol=PortProtocol(data.get("protocol", "FC")),
            speed=PortSpeed(data.get("speed", "32G")),
            state=PortState(data.get("state", "NORMAL")),
            wwn=data.get("wwn", ""),
            ip_address=data.get("ip_address"),
            tcp_port=data.get("tcp_port", 3260),
            node_id=data.get("node_id", 0),
            clpr_id=data.get("clpr_id", 0),
            alua_enabled=data.get("alua_enabled", True),
            port_attribute=port_attr,
            port_security_enabled=bool(data.get("port_security_enabled", True)),
            fabric_mode=bool(data.get("fabric_mode", True)),
            connection_type=conn_type,
            host_group_ids=list(data.get("host_group_ids", [])),
        )


@dataclass
class HostInitiator:
    """Registered HBA / Initiator identifier (FC WWPN, iSCSI IQN, or NVMe NQN)."""
    initiator_id: str                       # Normalized WWPN (e.g. "100000109B123456") or IQN
    host_id: str                            # Associated logical host (e.g. "HOST_SRV01")
    nickname: str = ""
    is_logged_in: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "initiator_id": self.initiator_id,
            "host_id": self.host_id,
            "nickname": self.nickname,
            "is_logged_in": self.is_logged_in,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HostInitiator":
        return cls(
            initiator_id=data["initiator_id"],
            host_id=data["host_id"],
            nickname=data.get("nickname", ""),
            is_logged_in=data.get("is_logged_in", True),
        )


@dataclass
class LunMapping:
    """Logical Unit Number (LUN) mapping binding an LDEV to a Host Group."""
    lun_id: int                             # 0 to 2047 (Documented limit: max 2,048 LUNs per Host Group)
    ldev_id: int                            # 0x0000 to 0xFFFF (Mapped Logical Device ID)
    host_group_id: int
    port_id: str
    is_command_device: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lun_id": self.lun_id,
            "ldev_id": self.ldev_id,
            "host_group_id": self.host_group_id,
            "port_id": self.port_id,
            "is_command_device": self.is_command_device,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LunMapping":
        return cls(
            lun_id=data["lun_id"],
            ldev_id=data["ldev_id"],
            host_group_id=data["host_group_id"],
            port_id=data["port_id"],
            is_command_device=data.get("is_command_device", False),
        )


@dataclass
class HostGroup:
    """Canonical Host Group (FC) / iSCSI Target / Host Object."""
    host_group_id: int                      # 0 to 254 (Max 255 per port)
    port_id: str                            # e.g. "CL1-A"
    name: str                               # e.g. "1@CL1-A_ORA_GRP"
    host_mode: HostMode = HostMode.MODE_00_STANDARD
    host_mode_options: List[int] = field(default_factory=list)  # Enabled HMO IDs e.g. [54, 68]
    registered_initiators: List[str] = field(default_factory=list)  # WWPNs / IQNs
    lun_mappings: Dict[int, LunMapping] = field(default_factory=dict)  # lun_id -> LunMapping
    is_iscsi_target: bool = False
    iscsi_target_alias: Optional[str] = None
    chap_enabled: bool = False

    @property
    def key(self) -> str:
        """Canonical key identifier: {port_id}:{host_group_id}."""
        return f"{self.port_id}:{self.host_group_id}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "host_group_id": self.host_group_id,
            "port_id": self.port_id,
            "name": self.name,
            "host_mode": self.host_mode.value,
            "host_mode_options": list(self.host_mode_options),
            "registered_initiators": list(self.registered_initiators),
            "lun_mappings": {str(k): v.to_dict() for k, v in self.lun_mappings.items()},
            "is_iscsi_target": self.is_iscsi_target,
            "iscsi_target_alias": self.iscsi_target_alias,
            "chap_enabled": self.chap_enabled,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HostGroup":
        hg = cls(
            host_group_id=data["host_group_id"],
            port_id=data["port_id"],
            name=data.get("name", ""),
            host_mode=HostMode(data.get("host_mode", "00")),
            host_mode_options=list(data.get("host_mode_options", [])),
            registered_initiators=list(data.get("registered_initiators", [])),
            is_iscsi_target=data.get("is_iscsi_target", False),
            iscsi_target_alias=data.get("iscsi_target_alias"),
            chap_enabled=data.get("chap_enabled", False),
        )
        if "lun_mappings" in data:
            for k, v in data["lun_mappings"].items():
                hg.lun_mappings[int(k)] = LunMapping.from_dict(v)
        return hg


@dataclass
class ConnectivityTopology:
    """Authoritative Connectivity Substrate Store in Canonical State."""
    ports: Dict[str, FrontEndPort] = field(default_factory=dict)
    host_groups: Dict[str, HostGroup] = field(default_factory=dict)  # "port_id:hg_id" -> HostGroup
    initiators: Dict[str, HostInitiator] = field(default_factory=dict)  # initiator_id -> HostInitiator

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ports": {k: v.to_dict() for k, v in self.ports.items()},
            "host_groups": {k: v.to_dict() for k, v in self.host_groups.items()},
            "initiators": {k: v.to_dict() for k, v in self.initiators.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConnectivityTopology":
        ct = cls()
        if "ports" in data:
            for k, v in data["ports"].items():
                ct.ports[k] = FrontEndPort.from_dict(v)
        if "host_groups" in data:
            for k, v in data["host_groups"].items():
                ct.host_groups[k] = HostGroup.from_dict(v)
        if "initiators" in data:
            for k, v in data["initiators"].items():
                ct.initiators[k] = HostInitiator.from_dict(v)
        return ct

    @classmethod
    def create_default(cls) -> "ConnectivityTopology":
        """Creates verified default VSP 5600 front-end port topology (4 FC 32Gbps ports across nodes)."""
        topology = cls()
        default_ports = [
            ("CL1-A", PortProtocol.FIBRE_CHANNEL, PortSpeed.SPEED_32G, "50060E8012345600", 0),
            ("CL1-B", PortProtocol.FIBRE_CHANNEL, PortSpeed.SPEED_32G, "50060E8012345601", 1),
            ("CL2-A", PortProtocol.FIBRE_CHANNEL, PortSpeed.SPEED_32G, "50060E8012345602", 2),
            ("CL2-B", PortProtocol.FIBRE_CHANNEL, PortSpeed.SPEED_32G, "50060E8012345603", 3),
        ]
        for port_id, protocol, speed, wwn, node_id in default_ports:
            port = FrontEndPort(
                port_id=port_id,
                protocol=protocol,
                speed=speed,
                state=PortState.NORMAL,
                wwn=wwn,
                node_id=node_id
            )
            topology.ports[port_id] = port

            # Create default Host Group 0 on each port
            hg0 = HostGroup(
                host_group_id=0,
                port_id=port_id,
                name=f"1@{port_id}",
                host_mode=HostMode.MODE_00_STANDARD
            )
            topology.host_groups[hg0.key] = hg0
            port.host_group_ids.append(0)

        return topology
