"""Authoritative Canonical State Tree for VSP 5600 / VSP 5600H Simulator.

Provides the single source of truth for all management adapters,
designed to be deterministically serializable for snapshot, restore, and replay.
"""

import copy
from dataclasses import asdict, dataclass, field
import json
from typing import Any, Dict, List, Optional

from vsp5600.domain.connectivity.models import (
    ConnectivityTopology,
    FrontEndPort,
    HostGroup,
    HostInitiator,
    HostMode,
    LunMapping,
    PortProtocol,
    PortSpeed,
    PortState,
)
from vsp5600.domain.hardware.models import (
    ControllerChassis,
    ControllerNode,
    DriveBox,
    DriveFamily,
    HardwareStatus,
    HardwareTopology,
    NodePair,
    PhysicalDrive,
    SystemModelType,
)
from vsp5600.domain.host.models import (
    Host,
    HostEnvironment,
    LogicalPath,
)
from vsp5600.domain.replication.common.models import (
    ConsistencyGroup,
    RemotePath,
    RemotePathGroup,
    RemotePathStatus,
    RemoteSystem,
    ReplicationType,
)
from vsp5600.domain.replication.gad.models import (
    GadIoMode,
    GadPair,
    GadPairStatus,
    QuorumDisk,
    QuorumDiskStatus,
)
from vsp5600.domain.replication.shadowimage import (
    ShadowImagePair,
    SiCopyOperation,
    SiHostAccess,
    SiPairStatus,
    SiSplitMode,
)
from vsp5600.domain.replication.thinimage.models import (
    ThinImagePair,
    TiPairStatus,
    TiPairType,
)
from vsp5600.domain.replication.truecopy.models import (
    TcFenceLevel,
    TcPairStatus,
    TrueCopyPair,
)
from vsp5600.domain.replication.universal_replicator.models import (
    UniversalReplicatorPair,
    UrJournal,
    UrJournalStatus,
    UrPairStatus,
)
from vsp5600.domain.storage.models import (
    LdevStatus,
    LogicalDevice,
    ParityGroup,
    ParityGroupStatus,
    PoolStatus,
    PoolType,
    ResourceGroup,
    StoragePool,
    VirtualStorageMachine,
)
from vsp5600.domain.uvm.models import UvmTopology


@dataclass
class SystemIdentity:
    """System Identity and Universal Microcode Baseline status (GAP-001)."""
    model: str = "VSP 5600"
    serial_number: int = 900001
    storage_device_id: str = "900001"        # REST Storage Device ID
    dkcmain_baseline: str = "Simulator Reference Profile (Not Modeled)"  # Universal firmware not confirmed (GAP-001)
    svp_baseline: str = "Simulator Reference Profile (Not Modeled)"      # Universal firmware not confirmed (GAP-001)
    svos_version: str = "9.8.6"              # Reference software version

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SystemIdentity":
        return cls(**data)


@dataclass
class StorageHierarchy:
    """LDEVs, Pools, Parity Groups, Resource Groups, and VSMs store."""
    ldevs: Dict[int, LogicalDevice] = field(default_factory=dict)
    pools: Dict[int, StoragePool] = field(default_factory=dict)
    parity_groups: Dict[str, ParityGroup] = field(default_factory=dict)
    resource_groups: Dict[int, ResourceGroup] = field(default_factory=dict)
    vsms: Dict[int, VirtualStorageMachine] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ldevs": {str(k): v.to_dict() for k, v in self.ldevs.items()},
            "pools": {str(k): v.to_dict() for k, v in self.pools.items()},
            "parity_groups": {str(k): v.to_dict() for k, v in self.parity_groups.items()},
            "resource_groups": {str(k): v.to_dict() for k, v in self.resource_groups.items()},
            "vsms": {str(k): v.to_dict() for k, v in self.vsms.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StorageHierarchy":
        sh = cls()
        if "ldevs" in data:
            for k, v in data["ldevs"].items():
                sh.ldevs[int(k)] = LogicalDevice.from_dict(v)

        if "pools" in data:
            for k, v in data["pools"].items():
                sh.pools[int(k)] = StoragePool.from_dict(v)

        if "parity_groups" in data:
            for k, v in data["parity_groups"].items():
                sh.parity_groups[k] = ParityGroup.from_dict(v)

        if "resource_groups" in data:
            for k, v in data["resource_groups"].items():
                sh.resource_groups[int(k)] = ResourceGroup.from_dict(v)

        if "vsms" in data:
            for k, v in data["vsms"].items():
                sh.vsms[int(k)] = VirtualStorageMachine.from_dict(v)

        return sh


class PairRegistryDict(dict):
    """Custom dictionary allowing multi-format pair lookups while preserving canonical keys."""
    def __getitem__(self, key):
        if super().__contains__(key):
            return super().__getitem__(key)
        if isinstance(key, str):
            parts = key.split(":")
            if len(parts) == 2:
                try:
                    pvol, mu = int(parts[0], 0), int(parts[1], 0)
                    for v in self.values():
                        if getattr(v, "pvol_ldev_id", None) == pvol and getattr(v, "mu_number", None) == mu:
                            return v
                except ValueError:
                    pass
            for v in self.values():
                if getattr(v, "pair_id", None) == key:
                    return v
        raise KeyError(key)

    def __contains__(self, key):
        if super().__contains__(key):
            return True
        if isinstance(key, str):
            parts = key.split(":")
            if len(parts) == 2:
                try:
                    pvol, mu = int(parts[0], 0), int(parts[1], 0)
                    for v in self.values():
                        if getattr(v, "pvol_ldev_id", None) == pvol and getattr(v, "mu_number", None) == mu:
                            return True
                except ValueError:
                    pass
            for v in self.values():
                if getattr(v, "pair_id", None) == key:
                    return True
        return False


@dataclass
class ProductReplicationStore:
    """Authoritative storage for all replication technologies."""
    shadowimage_pairs: Dict[str, ShadowImagePair] = field(default_factory=PairRegistryDict)
    thinimage_pairs: Dict[str, ThinImagePair] = field(default_factory=dict)
    truecopy_pairs: Dict[str, TrueCopyPair] = field(default_factory=dict)
    ur_journals: Dict[int, UrJournal] = field(default_factory=dict)
    ur_pairs: Dict[str, UniversalReplicatorPair] = field(default_factory=dict)
    gad_quorums: Dict[int, QuorumDisk] = field(default_factory=dict)
    gad_pairs: Dict[str, GadPair] = field(default_factory=dict)
    remote_systems: Dict[int, RemoteSystem] = field(default_factory=dict)
    consistency_groups: Dict[str, ConsistencyGroup] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "shadowimage_pairs": {
                k: {
                    "pvol_ldev_id": v.pvol_ldev_id,
                    "svol_ldev_id": v.svol_ldev_id,
                    "mu_number": v.mu_number,
                    "group_name": v.group_name,
                    "device_name": v.device_name,
                    "ctg_id": v.ctg_id,
                    "cascade_layer": v.cascade_layer,
                    "pair_status": getattr(v.pair_status, "value", str(v.pair_status)),
                    "copy_operation": getattr(v.copy_operation, "value", str(v.copy_operation)),
                    "split_mode": getattr(v.split_mode, "value", str(v.split_mode)),
                    "copy_pace": v.copy_pace,
                    "sync_percentage": v.sync_percentage,
                    "host_access_pvol": getattr(v.host_access_pvol, "value", str(v.host_access_pvol)),
                    "host_access_svol": getattr(v.host_access_svol, "value", str(v.host_access_svol)),
                    "created_at": v.created_at,
                    "last_split_at": v.last_split_at,
                    "differential_table_count": v.differential_table_count,
                    "pair_table_count": v.pair_table_count,
                }
                for k, v in self.shadowimage_pairs.items()
            },
            "thinimage_pairs": {k: v.to_dict() for k, v in self.thinimage_pairs.items()},
            "truecopy_pairs": {k: v.to_dict() for k, v in self.truecopy_pairs.items()},
            "ur_journals": {str(k): v.to_dict() for k, v in self.ur_journals.items()},
            "ur_pairs": {k: v.to_dict() for k, v in self.ur_pairs.items()},
            "gad_quorums": {str(k): v.to_dict() for k, v in self.gad_quorums.items()},
            "gad_pairs": {k: v.to_dict() for k, v in self.gad_pairs.items()},
            "remote_systems": {str(k): v.to_dict() for k, v in self.remote_systems.items()},
            "consistency_groups": {k: v.to_dict() for k, v in self.consistency_groups.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProductReplicationStore":
        store = cls()
        if "shadowimage_pairs" in data:
            for k, v in data["shadowimage_pairs"].items():
                pair = ShadowImagePair(
                    pvol_ldev_id=v["pvol_ldev_id"],
                    svol_ldev_id=v["svol_ldev_id"],
                    mu_number=v["mu_number"],
                    group_name=v.get("group_name", ""),
                    device_name=v.get("device_name", ""),
                    ctg_id=v.get("ctg_id"),
                    cascade_layer=v.get("cascade_layer", "L1"),
                    pair_status=SiPairStatus(v.get("pair_status", "COPY")),
                    copy_operation=SiCopyOperation(v.get("copy_operation", "Initial_Copy")),
                    split_mode=SiSplitMode(v.get("split_mode", "steady")),
                    copy_pace=v.get("copy_pace", 3),
                    sync_percentage=v.get("sync_percentage", 0),
                    host_access_pvol=SiHostAccess(v.get("host_access_pvol", "Read_Write")),
                    host_access_svol=SiHostAccess(v.get("host_access_svol", "Blocked")),
                    created_at=v.get("created_at", 0.0),
                    last_split_at=v.get("last_split_at"),
                    differential_table_count=v.get("differential_table_count", 1),
                    pair_table_count=v.get("pair_table_count", 1),
                )
                store.shadowimage_pairs[k] = pair

        if "thinimage_pairs" in data:
            for k, v in data["thinimage_pairs"].items():
                store.thinimage_pairs[k] = ThinImagePair.from_dict(v)

        if "truecopy_pairs" in data:
            for k, v in data["truecopy_pairs"].items():
                store.truecopy_pairs[k] = TrueCopyPair.from_dict(v)

        if "ur_journals" in data:
            for k, v in data["ur_journals"].items():
                store.ur_journals[int(k)] = UrJournal.from_dict(v)

        if "ur_pairs" in data:
            for k, v in data["ur_pairs"].items():
                store.ur_pairs[k] = UniversalReplicatorPair.from_dict(v)

        if "gad_quorums" in data:
            for k, v in data["gad_quorums"].items():
                store.gad_quorums[int(k)] = QuorumDisk.from_dict(v)

        if "gad_pairs" in data:
            for k, v in data["gad_pairs"].items():
                store.gad_pairs[k] = GadPair.from_dict(v)

        if "remote_systems" in data:
            for k, v in data["remote_systems"].items():
                store.remote_systems[int(k)] = RemoteSystem.from_dict(v)

        if "consistency_groups" in data:
            for k, v in data["consistency_groups"].items():
                store.consistency_groups[k] = ConsistencyGroup.from_dict(v)

        return store


@dataclass
class CanonicalStateTree:
    """Authoritative Canonical State Root."""
    system: SystemIdentity = field(default_factory=SystemIdentity)
    hardware: HardwareTopology = field(default_factory=HardwareTopology.create_default)
    storage: StorageHierarchy = field(default_factory=StorageHierarchy)
    connectivity: ConnectivityTopology = field(default_factory=ConnectivityTopology.create_default)
    host: HostEnvironment = field(default_factory=HostEnvironment.create_default)
    replication: ProductReplicationStore = field(default_factory=ProductReplicationStore)
    uvm: UvmTopology = field(default_factory=UvmTopology.create_default)
    audit_journal: List[Dict[str, Any]] = field(default_factory=list)
    events: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serializes canonical state tree to a deterministic dictionary."""
        return {
            "system": self.system.to_dict(),
            "hardware": self.hardware.to_dict(),
            "storage": self.storage.to_dict(),
            "connectivity": self.connectivity.to_dict(),
            "host": self.host.to_dict(),
            "replication": self.replication.to_dict(),
            "uvm": self.uvm.to_dict(),
            "audit_journal": copy.deepcopy(self.audit_journal),
            "events": copy.deepcopy(self.events),
        }

    def to_json(self) -> str:
        """Serializes canonical state tree to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, indent=2)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CanonicalStateTree":
        """Deserializes canonical state tree from dictionary."""
        return cls(
            system=SystemIdentity.from_dict(data.get("system", {})),
            hardware=HardwareTopology.from_dict(data.get("hardware", {})),
            storage=StorageHierarchy.from_dict(data.get("storage", {})),
            connectivity=ConnectivityTopology.from_dict(data.get("connectivity", {})),
            host=HostEnvironment.from_dict(data.get("host", {})),
            replication=ProductReplicationStore.from_dict(data.get("replication", {})),
            uvm=UvmTopology.from_dict(data["uvm"]) if "uvm" in data else UvmTopology.create_default(),
            audit_journal=copy.deepcopy(data.get("audit_journal", [])),
            events=copy.deepcopy(data.get("events", [])),
        )

    @classmethod
    def from_json(cls, json_str: str) -> "CanonicalStateTree":
        """Deserializes canonical state tree from JSON string."""
        return cls.from_dict(json.loads(json_str))

    def create_snapshot(self) -> Dict[str, Any]:
        """Creates an immutable snapshot of the current state."""
        return copy.deepcopy(self.to_dict())

    def restore_snapshot(self, snapshot: Dict[str, Any]) -> None:
        """Restores canonical state from a snapshot dictionary in-place."""
        restored = self.from_dict(snapshot)
        self.system = restored.system
        self.hardware = restored.hardware
        self.storage = restored.storage
        self.connectivity = restored.connectivity
        self.host = restored.host
        self.replication = restored.replication
        self.uvm = restored.uvm
        self.audit_journal = restored.audit_journal
        self.events = restored.events

    @classmethod
    def create_default(cls) -> "CanonicalStateTree":
        """Creates a pristine baseline VSP 5600 state with default hardware, storage, connectivity, and host environment."""
        state = cls()
        state.hardware = HardwareTopology.create_default(SystemModelType.VSP_5600)
        state.connectivity = ConnectivityTopology.create_default()
        state.host = HostEnvironment.create_default()

        # Create default Resource Group 0: meta_resource
        rg0 = ResourceGroup(
            resource_group_id=0,
            name="meta_resource"
        )
        state.storage.resource_groups[0] = rg0

        # Create default VSM 0
        vsm0 = VirtualStorageMachine(
            vsm_id=0,
            vsm_name="VSM_0",
            virtual_serial_number=900001,
            virtual_model="VSP 5600",
            resource_group_ids=[0]
        )
        state.storage.vsms[0] = vsm0

        # Create default Parity Group 1-1 (RAID6 6D+2P using 8 NVMe drives)
        pg_drives = [f"DRV-00-{i:02d}" for i in range(8)]
        pg_drive_cap = state.hardware.drives[pg_drives[0]].capacity_bytes
        total_pg_raw = 8 * pg_drive_cap
        usable_pg_cap = 6 * pg_drive_cap  # 6D+2P

        pg1_1 = ParityGroup(
            pg_id="1-1",
            raid_level="RAID6",
            layout="6D+2P",
            drive_family=DriveFamily.NVME_SSD,
            drive_ids=pg_drives,
            total_capacity_bytes=total_pg_raw,
            available_capacity_bytes=usable_pg_cap,
            status=ParityGroupStatus.NORMAL,
            resource_group_id=0
        )
        state.storage.parity_groups["1-1"] = pg1_1
        rg0.assigned_parity_group_ids.append("1-1")
        for d_id in pg_drives:
            state.hardware.drives[d_id].parity_group_id = "1-1"

        # Create default pool (Pool 0: DP-Pool 100 TB)
        pool0 = StoragePool(
            pool_id=0,
            pool_name="DP_POOL_0",
            pool_type=PoolType.DP,
            total_capacity_bytes=100 * 1024 * 1024 * 1024 * 1024,
            used_capacity_bytes=0
        )
        state.storage.pools[0] = pool0

        # Create initial test LDEVs (0x0000 to 0x000F, formatted 10 GB each)
        for ldev_id in range(16):
            ldev = LogicalDevice(
                ldev_id=ldev_id,
                name=f"LDEV_{ldev_id:04X}",
                size_bytes=10 * 1024 * 1024 * 1024,  # 10 GB
                status=LdevStatus.NML,
                emulation_type="OPEN-V",
                pool_id=0,
                is_formatted=True,
                resource_group_id=0
            )
            state.storage.ldevs[ldev_id] = ldev
            pool0.bound_ldev_ids.append(ldev_id)
            rg0.assigned_ldev_ids.append(ldev_id)

        return state


def seed_demo_topology(state: CanonicalStateTree) -> None:
    """Populates a baseline state tree with realistic demo hosts, paths, and replication topology.

    Kept separate from CanonicalStateTree.create_default() so automated conformance tests
    continue to run against a pristine baseline while the live simulator starts ready to explore.
    """
    # Ensure LDEVs 0..15 exist and pool 0 reflects allocated DP volume capacity
    pool0 = state.storage.pools.get(0)
    rg0 = state.storage.resource_groups.get(0)
    if pool0:
        for ldev_id in range(16):
            if ldev_id not in state.storage.ldevs:
                ldev = LogicalDevice(
                    ldev_id=ldev_id,
                    name=f"LDEV_{ldev_id:04X}",
                    size_bytes=10 * 1024 * 1024 * 1024,
                    status=LdevStatus.NML,
                    emulation_type="OPEN-V",
                    pool_id=0,
                    is_formatted=True,
                    resource_group_id=0
                )
                state.storage.ldevs[ldev_id] = ldev
            if ldev_id not in pool0.bound_ldev_ids:
                pool0.bound_ldev_ids.append(ldev_id)
            if rg0 and ldev_id not in rg0.assigned_ldev_ids:
                rg0.assigned_ldev_ids.append(ldev_id)
        pool0.used_capacity_bytes = sum(
            state.storage.ldevs[lid].size_bytes
            for lid in pool0.bound_ldev_ids
            if lid in state.storage.ldevs
        )

    # Seed Host Environment (Linux DB Host + ESXi Node)
    h1 = Host(
        host_id="HOST_01",
        name="Primary DB Host",
        os_profile="Linux",
        initiator_ids=["100000109B000001", "100000109B000002"],
    )
    h2 = Host(
        host_id="HOST_02",
        name="ESXi Hypervisor Node 01",
        os_profile="VMware ESXi",
        initiator_ids=["100000109B000003", "100000109B000004"],
    )
    state.host.hosts["HOST_01"] = h1
    state.host.hosts["HOST_02"] = h2

    # Wire Port Connectivity & Multi-Path LUN Mappings
    hg_cl1a = state.connectivity.host_groups.get("CL1-A:0")
    hg_cl1b = state.connectivity.host_groups.get("CL1-B:0")
    hg_cl2a = state.connectivity.host_groups.get("CL2-A:0")
    hg_cl2b = state.connectivity.host_groups.get("CL2-B:0")

    if hg_cl1a and hg_cl1b:
        hg_cl1a.registered_initiators = ["100000109B000001"]
        hg_cl1b.registered_initiators = ["100000109B000002"]
        hg_cl1a.lun_mappings[0] = LunMapping(lun_id=0, ldev_id=0, host_group_id=0, port_id="CL1-A")
        hg_cl1a.lun_mappings[1] = LunMapping(lun_id=1, ldev_id=1, host_group_id=0, port_id="CL1-A")
        hg_cl1b.lun_mappings[0] = LunMapping(lun_id=0, ldev_id=0, host_group_id=0, port_id="CL1-B")
        hg_cl1b.lun_mappings[1] = LunMapping(lun_id=1, ldev_id=1, host_group_id=0, port_id="CL1-B")

    if hg_cl2a and hg_cl2b:
        hg_cl2a.registered_initiators = ["100000109B000003"]
        hg_cl2b.registered_initiators = ["100000109B000004"]
        hg_cl2a.lun_mappings[0] = LunMapping(lun_id=0, ldev_id=2, host_group_id=0, port_id="CL2-A")
        hg_cl2a.lun_mappings[1] = LunMapping(lun_id=1, ldev_id=3, host_group_id=0, port_id="CL2-A")
        hg_cl2b.lun_mappings[0] = LunMapping(lun_id=0, ldev_id=2, host_group_id=0, port_id="CL2-B")
        hg_cl2b.lun_mappings[1] = LunMapping(lun_id=1, ldev_id=3, host_group_id=0, port_id="CL2-B")

    # Seed Replication Topology
    # 1. ShadowImage Pairs
    si1 = ShadowImagePair(
        pvol_ldev_id=0,
        svol_ldev_id=1,
        mu_number=0,
        group_name="SI_DEMO_GRP",
        device_name="si_pair_01",
        pair_status=SiPairStatus.PAIR,
        copy_operation=SiCopyOperation.IDLE,
        sync_percentage=100,
        host_access_pvol=SiHostAccess.READ_WRITE,
        host_access_svol=SiHostAccess.BLOCKED,
    )
    si2 = ShadowImagePair(
        pvol_ldev_id=2,
        svol_ldev_id=3,
        mu_number=0,
        group_name="SI_DEMO_GRP",
        device_name="si_pair_02",
        pair_status=SiPairStatus.PSUS,
        copy_operation=SiCopyOperation.IDLE,
        sync_percentage=100,
        host_access_pvol=SiHostAccess.READ_WRITE,
        host_access_svol=SiHostAccess.READ_WRITE,
    )
    state.replication.shadowimage_pairs[si1.pair_id] = si1
    state.replication.shadowimage_pairs[si2.pair_id] = si2

    # 2. Thin Image Snapshots (distinct snapshot_ids for unambiguous REST targeting)
    ti1 = ThinImagePair(
        pvol_ldev_id=4,
        svol_ldev_id=5,
        snapshot_pool_id=0,
        snapshot_id=1,
        pair_type=TiPairType.SNAPSHOT,
        pair_status=TiPairStatus.PSUS,
        group_name="TI_DEMO_GRP",
        sync_percentage=100,
    )
    ti2 = ThinImagePair(
        pvol_ldev_id=6,
        svol_ldev_id=7,
        snapshot_pool_id=0,
        snapshot_id=2,
        pair_type=TiPairType.SNAPSHOT,
        pair_status=TiPairStatus.PAIR,
        group_name="TI_DEMO_GRP",
        sync_percentage=100,
    )
    state.replication.thinimage_pairs[ti1.pair_id] = ti1
    state.replication.thinimage_pairs[ti2.pair_id] = ti2

    # 3. Remote System with Path Group & Dual Remote Paths (so TC/UR/GAD path faults propagate realistically)
    rs = RemoteSystem(
        serial_number=900002,
        model="VSP 5600",
        path_groups={
            0: RemotePathGroup(
                path_group_id=0,
                remote_system_serial=900002,
                min_paths=1,
                paths={
                    1: RemotePath(path_id="1", local_port_id="CL1-A", remote_port_id="CL1-A", status=RemotePathStatus.NORMAL),
                    2: RemotePath(path_id="2", local_port_id="CL1-B", remote_port_id="CL1-B", status=RemotePathStatus.NORMAL),
                },
            )
        },
    )
    state.replication.remote_systems[900002] = rs

    # 4. TrueCopy Pair
    tc1 = TrueCopyPair(
        local_ldev_id=8,
        remote_serial=900002,
        remote_ldev_id=8,
        path_group_id=0,
        pair_status=TcPairStatus.PAIR,
        fence_level=TcFenceLevel.DATA,
        sync_percentage=100,
    )
    state.replication.truecopy_pairs[tc1.pair_id] = tc1

    # 5. UR Journal & Pair
    j0 = UrJournal(
        journal_id=0,
        status=UrJournalStatus.NORMAL,
        journal_volume_ldevs=[14, 15],
    )
    ur1 = UniversalReplicatorPair(
        local_ldev_id=10,
        remote_serial=900002,
        remote_ldev_id=10,
        journal_id=0,
        mirror_id=0,
        path_group_id=0,
        pair_status=UrPairStatus.PAIR,
        sync_percentage=100,
    )
    state.replication.ur_journals[0] = j0
    state.replication.ur_pairs[ur1.pair_id] = ur1

    # 6. GAD Quorum & Pair
    q0 = QuorumDisk(
        quorum_id=0,
        remote_serial=900002,
        status=QuorumDiskStatus.NORMAL,
        external_ldev_id=12,
    )
    gad1 = GadPair(
        local_ldev_id=12,
        remote_serial=900002,
        remote_ldev_id=12,
        quorum_id=0,
        path_group_id=0,
        pair_status=GadPairStatus.PAIR,
        io_mode=GadIoMode.MIRROR,
        sync_percentage=100,
    )
    state.replication.gad_quorums[0] = q0
    state.replication.gad_pairs[gad1.pair_id] = gad1
