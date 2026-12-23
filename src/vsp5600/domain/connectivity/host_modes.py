"""Host Mode and Host Mode Option (HMO) Definitions and Validation.

Authoritative source: Provisioning Guide for Open Systems (MK-98RD9015-13 p. 115-135).
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Set

from vsp5600.core.errors import PreconditionError
from vsp5600.domain.connectivity.models import HostMode


@dataclass(frozen=True)
class HostModeInfo:
    """Documented Host Mode specification."""
    mode: HostMode
    name: str
    description: str
    supported_hmos: Set[int]


@dataclass(frozen=True)
class HostModeOptionInfo:
    """Documented Host Mode Option (HMO) specification."""
    hmo_id: int
    name: str
    description: str
    applicable_modes: Set[HostMode]


# Documented Host Modes (MK-98RD9015-13 p. 115)
DOCUMENTED_HOST_MODES: Dict[str, HostModeInfo] = {
    "00": HostModeInfo(
        mode=HostMode.MODE_00_STANDARD,
        name="Standard",
        description="Standard Open Systems, Windows, Generic Open Systems initiator",
        supported_hmos={2, 6, 7, 12, 13, 15, 22, 25, 40, 54, 63, 68, 73, 80, 88, 110, 114, 122, 131}
    ),
    "01": HostModeInfo(
        mode=HostMode.MODE_01_SOLARIS,
        name="Solaris",
        description="Oracle Solaris (SPARC / x86)",
        supported_hmos={6, 7, 13, 22, 54, 68, 80, 114}
    ),
    "03": HostModeInfo(
        mode=HostMode.MODE_03_AIX,
        name="AIX",
        description="IBM AIX platform",
        supported_hmos={6, 7, 13, 22, 40, 54, 68, 80, 114}
    ),
    "05": HostModeInfo(
        mode=HostMode.MODE_05_TRU64,
        name="Tru64",
        description="HP Tru64 UNIX",
        supported_hmos={6, 7, 13, 22, 54, 68}
    ),
    "07": HostModeInfo(
        mode=HostMode.MODE_07_HP_UX,
        name="HP-UX",
        description="HP-UX operating environment",
        supported_hmos={6, 7, 13, 22, 40, 54, 68, 80}
    ),
    "09": HostModeInfo(
        mode=HostMode.MODE_09_LINUX,
        name="Linux",
        description="Red Hat Enterprise Linux, SUSE, Oracle Linux",
        supported_hmos={2, 6, 7, 13, 22, 40, 54, 63, 68, 73, 80, 88, 110, 114, 122, 131}
    ),
    "0A": HostModeInfo(
        mode=HostMode.MODE_0A_OVMS,
        name="OpenVMS",
        description="OpenVMS operating system",
        supported_hmos={6, 7, 13, 22, 54, 68}
    ),
    "0C": HostModeInfo(
        mode=HostMode.MODE_0C_VMWARE,
        name="VMware",
        description="VMware ESXi / vSphere Virtualization",
        supported_hmos={2, 6, 7, 12, 13, 22, 40, 54, 63, 68, 73, 80, 88, 110, 114, 122, 131}
    ),
    "0F": HostModeInfo(
        mode=HostMode.MODE_0F_WINDOWS,
        name="Windows",
        description="Microsoft Windows Server / Failover Cluster",
        supported_hmos={2, 6, 7, 12, 13, 22, 40, 54, 68, 73, 80, 88, 110, 114, 122, 131}
    ),
    "21": HostModeInfo(
        mode=HostMode.MODE_21_HYPER_V,
        name="Hyper-V",
        description="Microsoft Windows Server Hyper-V",
        supported_hmos={2, 6, 7, 12, 13, 22, 40, 54, 68, 73, 80, 88, 110, 114, 122, 131}
    ),
    "2C": HostModeInfo(
        mode=HostMode.MODE_2C_LINUX_NVME,
        name="Linux NVMe",
        description="Linux host utilizing NVMe-oF target connectivity",
        supported_hmos={54, 68, 114}
    ),
}

# Verified Host Mode Options (MK-98RD9015-13 p. 118-135)
DOCUMENTED_HOST_MODE_OPTIONS: Dict[int, HostModeOptionInfo] = {
    2: HostModeOptionInfo(2, "VERIFY_CMD_RESPONSE", "Enables VERIFY command standard SCSI compliance", {HostMode.MODE_00_STANDARD, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    6: HostModeOptionInfo(6, "TPRLO_DISCONNECT", "Third party process logout disconnection handling", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    7: HostModeOptionInfo(7, "AUTO_LUN_RECOGNITION", "Automatic LUN recognition / inquiry string optimization", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    12: HostModeOptionInfo(12, "EXTENDED_INQUIRY", "Returns extended SCSI inquiry data for virtualization", {HostMode.MODE_00_STANDARD, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS, HostMode.MODE_21_HYPER_V}),
    13: HostModeOptionInfo(13, "PORT_ROUTING_CONTROL", "Port link-down event communication to cluster nodes", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    15: HostModeOptionInfo(15, "INQUIRY_SERIAL_PADDING", "Standard serial number padding in Inquiry page 80h", {HostMode.MODE_00_STANDARD}),
    22: HostModeOptionInfo(22, "RETRY_DELAY_OVERRIDE", "Override default retry delay for fast failover", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    25: HostModeOptionInfo(25, "COMMAND_QUEUE_DEPTH", "Dynamic queue full status response regulation", {HostMode.MODE_00_STANDARD}),
    40: HostModeOptionInfo(40, "TASK_SET_FULL_RESPONSE", "Returns Task Set Full status upon command starvation", {HostMode.MODE_00_STANDARD, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    54: HostModeOptionInfo(54, "REPORT_LUNS_ACCELERATION", "High performance REPORT LUNS command processing", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS, HostMode.MODE_2C_LINUX_NVME}),
    63: HostModeOptionInfo(63, "VAAI_XCOPY_SUPPORT", "VMware vStorage APIs for Array Integration (VAAI) XCOPY primitive", {HostMode.MODE_00_STANDARD, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE}),
    68: HostModeOptionInfo(68, "ALUA_EXPLICIT_MODE", "Asymmetric Logical Unit Access (ALUA) mode handling for multipathing", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS, HostMode.MODE_2C_LINUX_NVME}),
    73: HostModeOptionInfo(73, "WSAME_UNMAP_SUPPORT", "SCSI WRITE SAME / UNMAP space reclamation support", {HostMode.MODE_00_STANDARD, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    80: HostModeOptionInfo(80, "PAGE_83_DESCRIPTORS", "Extended NAA-format Device Identification descriptors", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_07_HP_UX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    88: HostModeOptionInfo(88, "CLUSTER_TAKEOVER_RETRY", "Cluster takeover path inquiry retry extension", {HostMode.MODE_00_STANDARD, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    110: HostModeOptionInfo(110, "UNMAP_BLOCK_LIMIT", "Optimizes Maximum Unmap LBA Count in Block Limits VPD", {HostMode.MODE_00_STANDARD, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
    114: HostModeOptionInfo(114, "FAST_PATH_FAILOVER", "Ultra-low latency path transition signaling", {HostMode.MODE_00_STANDARD, HostMode.MODE_01_SOLARIS, HostMode.MODE_03_AIX, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS, HostMode.MODE_2C_LINUX_NVME}),
    122: HostModeOptionInfo(122, "NVME_DISCOVERY_NOTIFY", "Asynchronous discovery log change event notification", {HostMode.MODE_00_STANDARD, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE}),
    131: HostModeOptionInfo(131, "VVOL_EP_OPTIMIZATION", "VMware Virtual Volumes Protocol Endpoint command routing", {HostMode.MODE_00_STANDARD, HostMode.MODE_09_LINUX, HostMode.MODE_0C_VMWARE, HostMode.MODE_0F_WINDOWS}),
}


def validate_host_mode(mode_val: str) -> HostMode:
    """Validates and returns normalized HostMode enum."""
    if mode_val not in DOCUMENTED_HOST_MODES:
        raise PreconditionError(
            f"Invalid Host Mode '{mode_val}'. Supported modes: {sorted(list(DOCUMENTED_HOST_MODES.keys()))}"
        )
    return DOCUMENTED_HOST_MODES[mode_val].mode


def validate_host_mode_option(hmo_id: int, host_mode: HostMode) -> None:
    """Validates that HMO ID is documented and applicable to the specified host mode."""
    if hmo_id not in DOCUMENTED_HOST_MODE_OPTIONS:
        raise PreconditionError(f"Invalid or undocumented Host Mode Option ID: {hmo_id}")
    
    hmo_info = DOCUMENTED_HOST_MODE_OPTIONS[hmo_id]
    if host_mode not in hmo_info.applicable_modes:
        raise PreconditionError(
            f"HMO {hmo_id} ({hmo_info.name}) is not supported for Host Mode '{host_mode.value}'"
        )
