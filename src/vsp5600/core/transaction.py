"""17-Stage Transaction Engine & Validator Pipeline.

Every mutating operation (from CCI CLI, REST API, or Simulation Harness) must execute through
this authoritative transaction coordinator.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from vsp5600.core.clock import SimulationClock
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError, SimulatorError
from vsp5600.core.locking import ResourceKey, ResourceLockManager, ResourceLockType
from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.connectivity.host_modes import (
    validate_host_mode,
    validate_host_mode_option,
)
from vsp5600.domain.connectivity.models import (
    FrontEndPort,
    HostGroup,
    HostInitiator,
    HostMode,
    LunMapping,
    PathState,
    PortState,
)
from vsp5600.domain.connectivity.validation import (
    MAX_HOST_GROUPS_PER_PORT,
    MAX_LUNS_PER_HOST_GROUP,
    validate_host_group_creation,
    validate_initiator_registration,
    validate_lun_mapping,
)
from vsp5600.domain.hardware.capabilities import HardwareLimits
from vsp5600.domain.hardware.models import DriveFamily
from vsp5600.domain.host.models import (
    Host,
    LogicalPath,
)
from vsp5600.domain.replication.common.limits import (
    validate_ctg_id,
    validate_remote_path_group_limits,
)
from vsp5600.domain.replication.common.models import (
    ConsistencyGroup,
    RemotePath,
    RemotePathGroup,
    RemotePathStatus,
    RemoteSystem,
    ReplicationType,
)
from vsp5600.domain.replication.common.validation import (
    validate_capacity_match,
    validate_ldev_for_replication,
)
from vsp5600.domain.replication.gad.engine import GadEngine
from vsp5600.domain.replication.gad.models import (
    GadIoMode,
    GadPair,
    GadPairStatus,
    QuorumDisk,
    QuorumDiskStatus,
)
from vsp5600.domain.replication.shadowimage import (
    ShadowImageEngine,
    ShadowImagePair,
    SiCopyOperation,
    SiHostAccess,
    SiPairStatus,
    SiSplitMode,
)
from vsp5600.domain.replication.thinimage.engine import ThinImageEngine
from vsp5600.domain.replication.thinimage.models import (
    ThinImagePair,
    TiPairStatus,
    TiPairType,
)
from vsp5600.domain.replication.truecopy.engine import TrueCopyEngine
from vsp5600.domain.replication.truecopy.models import (
    TcCopyPace,
    TcFenceLevel,
    TcPairStatus,
    TrueCopyPair,
)
from vsp5600.domain.replication.universal_replicator.engine import (
    UniversalReplicatorEngine,
)
from vsp5600.domain.replication.universal_replicator.models import (
    UniversalReplicatorPair,
    UrJournal,
    UrJournalStatus,
    UrPairStatus,
)
from vsp5600.domain.storage.capacity import (
    align_capacity_to_block,
    calculate_raid_usable_capacity,
    validate_ldev_capacity_request,
)
from vsp5600.domain.storage.dependencies import StorageDependencyGraph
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


@dataclass
class TransactionContext:
    """Carries transaction execution metadata through the 17 stages."""
    tx_id: str
    caller_interface: str                   # "CCI" or "REST" or "SIM_CONTROL"
    session_id: str
    command_name: str
    params: Dict[str, Any]
    required_locks: List[ResourceKey] = field(default_factory=list)
    acquired_locks: List[ResourceKey] = field(default_factory=list)
    resolved_resources: Dict[str, Any] = field(default_factory=dict)
    plan_deltas: Dict[str, Any] = field(default_factory=dict)
    generated_events: List[Dict[str, Any]] = field(default_factory=list)
    execution_start_sim_time: float = 0.0


class TransactionEngine:
    """Authoritative Transaction Pipeline Coordinator."""

    def __init__(
        self,
        state: CanonicalStateTree,
        clock: SimulationClock,
        lock_manager: ResourceLockManager
    ):
        self.state = state
        self.clock = clock
        self.lock_manager = lock_manager

    @property
    def locks(self) -> ResourceLockManager:
        return self.lock_manager

    # -------------------------------------------------------------------------
    # Helper stages
    # -------------------------------------------------------------------------

    def _stage_authenticate(self, ctx: TransactionContext) -> None:
        """Stage 1: Verify caller session credentials."""
        if not ctx.session_id:
            raise PreconditionError("Authentication required: missing session_id", ssb1="2E31", ssb2="0001")

    def _stage_authorize(self, ctx: TransactionContext) -> None:
        """Stage 2: Verify RBAC permissions (GAP-005)."""
        pass

    def _stage_validate_capability_license_firmware(self, ctx: TransactionContext) -> None:
        """Stages 6, 7, 8: Hardware capability, product license, and firmware checks."""
        pass

    # -------------------------------------------------------------------------
    # ShadowImage Operations Pipeline
    # -------------------------------------------------------------------------

    def execute_si_paircreate(
        self,
        pvol_id: int,
        svol_id: int,
        mu_number: int = 0,
        group_name: str = "",
        device_name: str = "",
        copy_pace: int = 3,
        split_immediately: bool = False,
        split_mode: SiSplitMode = SiSplitMode.STEADY,
        ctg_id: Optional[int] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        """Executes ShadowImage paircreate transaction through 17-stage pipeline."""
        ctx = TransactionContext(
            tx_id=str(uuid.uuid4()),
            caller_interface=caller_interface,
            session_id=session_id,
            command_name="paircreate",
            params={
                "pvol_id": pvol_id,
                "svol_id": svol_id,
                "mu_number": mu_number,
                "copy_pace": copy_pace,
                "split_immediately": split_immediately
            },
            execution_start_sim_time=self.clock.current_time
        )

        # Stage 1: Authenticate
        self._stage_authenticate(ctx)
        # Stage 2: Authorize
        self._stage_authorize(ctx)
        # Stage 3: Validate Syntax
        if copy_pace < 1 or copy_pace > 15:
            raise PreconditionError(f"Copy pace {copy_pace} out of range (1..15)", ssb1="2E31", ssb2="2310")

        # Stage 4: Resolve Resources
        pvol = self.state.storage.ldevs.get(pvol_id)
        if not pvol:
            raise ResourceNotFoundError("P-VOL LDEV", f"0x{pvol_id:04X}")
        svol = self.state.storage.ldevs.get(svol_id)
        if not svol:
            raise ResourceNotFoundError("S-VOL LDEV", f"0x{svol_id:04X}")

        ctx.resolved_resources["pvol"] = pvol
        ctx.resolved_resources["svol"] = svol

        # Stage 5: Validate Preconditions
        existing_pairs = list(self.state.replication.shadowimage_pairs.values())
        ShadowImageEngine.validate_paircreate(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=mu_number,
            pvol_size_bytes=pvol.size_bytes,
            svol_size_bytes=svol.size_bytes,
            pvol_emulation=pvol.emulation_type,
            svol_emulation=svol.emulation_type,
            existing_pairs=existing_pairs,
            ctg_id=ctg_id
        )

        # Stages 6, 7, 8: Capabilities, License, Firmware
        self._stage_validate_capability_license_firmware(ctx)

        # Stage 9: Acquire Locks
        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pvol_id:04X}")
        svol_lock = ResourceKey(ResourceLockType.LDEV, f"{svol_id:04X}")
        pair_key = f"{pvol_id:04X}:{svol_id:04X}:MU{mu_number}"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        required_locks = [pvol_lock, svol_lock, pair_lock]
        ctx.required_locks = required_locks

        with self.lock_manager.hold_locks(
            keys=required_locks,
            session_id=ctx.session_id,
            current_time=self.clock.current_time,
            description=f"paircreate {pair_key}"
        ):
            # Stage 10: Build Plan
            diff_tables, pair_tables = ShadowImageEngine.calculate_differential_tables(pvol.size_bytes)
            
            initial_status = SiPairStatus.COPY
            initial_op = SiCopyOperation.INITIAL_COPY

            new_pair = ShadowImagePair(
                pvol_ldev_id=pvol_id,
                svol_ldev_id=svol_id,
                mu_number=mu_number,
                group_name=group_name,
                device_name=device_name,
                ctg_id=ctg_id,
                cascade_layer="L1",
                pair_status=initial_status,
                copy_operation=initial_op,
                split_mode=split_mode,
                copy_pace=copy_pace,
                sync_percentage=0,
                host_access_pvol=SiHostAccess.READ_WRITE,
                host_access_svol=SiHostAccess.BLOCKED,
                created_at=self.clock.current_time,
                differential_table_count=diff_tables,
                pair_table_count=pair_tables
            )

            # Stage 11: Apply Atomically
            self.state.replication.shadowimage_pairs[pair_key] = new_pair
            for cg in self.state.replication.consistency_groups.values():
                if cg.replication_type == ReplicationType.SHADOWIMAGE:
                    if (ctg_id is not None and cg.ctg_id == ctg_id) or (group_name and cg.group_name == group_name):
                        if pair_key not in cg.pair_ids:
                            cg.pair_ids.append(pair_key)

            # Schedule background initial copy progression
            copy_rate_mb_per_sec = copy_pace * 10.0
            duration_seconds = max(1.0, (pvol.size_bytes / (1024 * 1024)) / copy_rate_mb_per_sec)

            def _complete_initial_copy():
                if pair_key in self.state.replication.shadowimage_pairs:
                    pair = self.state.replication.shadowimage_pairs[pair_key]
                    if pair.pair_status == SiPairStatus.COPY and pair.copy_operation == SiCopyOperation.INITIAL_COPY:
                        if split_immediately:
                            pair.pair_status = SiPairStatus.PSUS
                            pair.copy_operation = SiCopyOperation.IDLE
                            pair.sync_percentage = 100
                            pair.host_access_svol = SiHostAccess.READ_WRITE
                            pair.last_split_at = self.clock.current_time
                        else:
                            pair.pair_status = SiPairStatus.PAIR
                            pair.copy_operation = SiCopyOperation.IDLE
                            pair.sync_percentage = 100

            self.clock.schedule(
                delay_seconds=duration_seconds,
                callback=_complete_initial_copy,
                description=f"Initial Copy complete {pair_key}"
            )

            # Stage 12: Calculate Derived State
            # Stage 13: Generate Events
            event = {
                "event_id": str(uuid.uuid4()),
                "event_type": "SI_PAIR_CREATED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key,
                "pvol": pvol_id,
                "svol": svol_id,
                "mu": mu_number,
                "status": initial_status.value
            }
            self.state.events.append(event)
            ctx.generated_events.append(event)

            # Stage 14: Generate SIM
            # Stage 15: Write Audit Journal
            audit_entry = {
                "tx_id": ctx.tx_id,
                "timestamp": self.clock.current_time,
                "interface": ctx.caller_interface,
                "caller": ctx.caller_interface,
                "session_id": ctx.session_id,
                "command": "paircreate",
                "pair_id": pair_key,
                "status": "SUCCESS"
            }
            self.state.audit_journal.append(audit_entry)

            # Stage 16: Release Locks handled by context manager
            # Stage 17: Format Response
            return new_pair

    def execute_si_pairsplit(
        self,
        pvol_id: int,
        svol_id: Optional[int] = None,
        mu_number: int = 0,
        split_mode: SiSplitMode = SiSplitMode.STEADY,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        """Executes ShadowImage pairsplit transaction."""
        pair = None
        for p in self.state.replication.shadowimage_pairs.values():
            if p.pvol_ldev_id == pvol_id and p.mu_number == mu_number:
                if svol_id is None or p.svol_ldev_id == svol_id:
                    pair = p
                    break

        if not pair:
            raise ResourceNotFoundError("ShadowImage Pair", f"P-VOL 0x{pvol_id:04X} MU#{mu_number}")

        ShadowImageEngine.validate_pairsplit(pair)

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}")
        svol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.svol_ldev_id:04X}")
        pair_key = f"{pair.pvol_ldev_id:04X}:{pair.svol_ldev_id:04X}:MU{mu_number}"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([pvol_lock, svol_lock, pair_lock], session_id, self.clock.current_time):
            pair.split_mode = split_mode
            pair.last_split_at = self.clock.current_time

            if split_mode == SiSplitMode.QUICK:
                pair.pair_status = SiPairStatus.PSUS_SP
                pair.copy_operation = SiCopyOperation.QUICK_SPLIT
                pair.host_access_svol = SiHostAccess.READ_WRITE

                def _complete_quick_split():
                    if pair_key in self.state.replication.shadowimage_pairs:
                        p = self.state.replication.shadowimage_pairs[pair_key]
                        if p.pair_status == SiPairStatus.PSUS_SP:
                            p.pair_status = SiPairStatus.PSUS
                            p.copy_operation = SiCopyOperation.IDLE

                self.clock.schedule(
                    delay_seconds=5.0,
                    callback=_complete_quick_split,
                    description=f"Quick Split complete {pair_key}"
                )
            else:
                pair.pair_status = SiPairStatus.COPY_SP
                pair.copy_operation = SiCopyOperation.STEADY_SPLIT
                pair.host_access_svol = SiHostAccess.BLOCKED

                def _complete_steady_split():
                    if pair_key in self.state.replication.shadowimage_pairs:
                        p = self.state.replication.shadowimage_pairs[pair_key]
                        if p.pair_status == SiPairStatus.COPY_SP:
                            p.pair_status = SiPairStatus.PSUS
                            p.copy_operation = SiCopyOperation.IDLE
                            p.host_access_svol = SiHostAccess.READ_WRITE

                self.clock.schedule(
                    delay_seconds=10.0,
                    callback=_complete_steady_split,
                    description=f"Steady Split complete {pair_key}"
                )

            # Audit
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "caller": caller_interface,
                "session_id": session_id,
                "command": "pairsplit",
                "pair_id": pair_key,
                "split_mode": split_mode.value,
                "status": "SUCCESS"
            })
            return pair

    def execute_si_pairresync(
        self,
        pvol_id: int,
        svol_id: Optional[int] = None,
        mu_number: int = 0,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        """Executes ShadowImage pairresync transaction."""
        pair = None
        for p in self.state.replication.shadowimage_pairs.values():
            if p.pvol_ldev_id == pvol_id and p.mu_number == mu_number:
                if svol_id is None or p.svol_ldev_id == svol_id:
                    pair = p
                    break

        if not pair:
            raise ResourceNotFoundError("ShadowImage Pair", f"P-VOL 0x{pvol_id:04X} MU#{mu_number}")

        ShadowImageEngine.validate_pairresync(pair)

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}")
        svol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.svol_ldev_id:04X}")
        pair_key = f"{pair.pvol_ldev_id:04X}:{pair.svol_ldev_id:04X}:MU{mu_number}"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([pvol_lock, svol_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = SiPairStatus.COPY_RS
            pair.copy_operation = SiCopyOperation.DELTA_RESYNC
            pair.host_access_svol = SiHostAccess.BLOCKED

            def _complete_resync():
                if pair_key in self.state.replication.shadowimage_pairs:
                    p = self.state.replication.shadowimage_pairs[pair_key]
                    if p.pair_status == SiPairStatus.COPY_RS:
                        p.pair_status = SiPairStatus.PAIR
                        p.copy_operation = SiCopyOperation.IDLE
                        p.sync_percentage = 100

            self.clock.schedule(
                delay_seconds=5.0,
                callback=_complete_resync,
                description=f"Resync complete {pair_key}"
            )

            # Audit
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "caller": caller_interface,
                "session_id": session_id,
                "command": "pairresync",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_si_pairdelete(
        self,
        pvol_id: int,
        svol_id: Optional[int] = None,
        mu_number: int = 0,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Executes ShadowImage pairdelete transaction."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.shadowimage_pairs.items():
            if p.pvol_ldev_id == pvol_id and p.mu_number == mu_number:
                if svol_id is None or p.svol_ldev_id == svol_id:
                    pair = p
                    pair_key = k
                    break

        if not pair or not pair_key:
            raise ResourceNotFoundError("ShadowImage Pair", f"P-VOL 0x{pvol_id:04X} MU#{mu_number}")

        ShadowImageEngine.validate_pairdelete(pair)

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}")
        svol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.svol_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([pvol_lock, svol_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = SiPairStatus.SMPL
            pair.copy_operation = SiCopyOperation.IDLE
            pair.sync_percentage = 0
            del self.state.replication.shadowimage_pairs[pair_key]
            for cg in self.state.replication.consistency_groups.values():
                if pair_key in cg.pair_ids:
                    cg.pair_ids.remove(pair_key)

            # Audit
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "caller": caller_interface,
                "session_id": session_id,
                "command": "pairdelete",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })

    # -------------------------------------------------------------------------
    # Core Storage & Hardware Operations Pipeline (Phase 3)
    # -------------------------------------------------------------------------

    def execute_create_parity_group(
        self,
        pg_id: str,
        raid_level: str,
        layout: str,
        drive_ids: List[str],
        clpr_id: int = 0,
        resource_group_id: int = 0,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ParityGroup:
        """Creates a Parity Group with documented RAID layout and drives."""
        # Validate Dependency & Drive Compatibility
        StorageDependencyGraph.validate_parity_group_creation(
            pg_id=pg_id,
            drive_ids=drive_ids,
            hardware=self.state.hardware,
            storage=self.state.storage
        )

        drive_0 = self.state.hardware.drives[drive_ids[0]]
        raw_cap, usable_cap = calculate_raid_usable_capacity(
            raid_level=raid_level,
            layout=layout,
            single_drive_capacity_bytes=drive_0.capacity_bytes
        )

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        rg_lock = ResourceKey(ResourceLockType.RESOURCE_GROUP, str(resource_group_id))

        with self.lock_manager.hold_locks([sys_lock, rg_lock], session_id, self.clock.current_time):
            pg = ParityGroup(
                pg_id=pg_id,
                raid_level=raid_level,
                layout=layout,
                drive_family=drive_0.family,
                drive_ids=list(drive_ids),
                total_capacity_bytes=raw_cap,
                available_capacity_bytes=usable_cap,
                status=ParityGroupStatus.NORMAL,
                clpr_id=clpr_id,
                resource_group_id=resource_group_id
            )
            self.state.storage.parity_groups[pg_id] = pg
            for d_id in drive_ids:
                self.state.hardware.drives[d_id].parity_group_id = pg_id

            if resource_group_id in self.state.storage.resource_groups:
                rg = self.state.storage.resource_groups[resource_group_id]
                if pg_id not in rg.assigned_parity_group_ids:
                    rg.assigned_parity_group_ids.append(pg_id)

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "PARITY_GROUP_CREATED",
                "timestamp": self.clock.current_time,
                "pg_id": pg_id,
                "raid_level": raid_level,
                "layout": layout
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_parity_group",
                "pg_id": pg_id,
                "status": "SUCCESS"
            })
            return pg

    def execute_delete_parity_group(
        self,
        pg_id: str,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a Parity Group after validating zero dependent LDEVs."""
        StorageDependencyGraph.validate_parity_group_deletion(pg_id, self.state.storage)
        pg = self.state.storage.parity_groups[pg_id]

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        rg_lock = ResourceKey(ResourceLockType.RESOURCE_GROUP, str(pg.resource_group_id))

        with self.lock_manager.hold_locks([sys_lock, rg_lock], session_id, self.clock.current_time):
            for d_id in pg.drive_ids:
                if d_id in self.state.hardware.drives:
                    self.state.hardware.drives[d_id].parity_group_id = None

            if pg.resource_group_id in self.state.storage.resource_groups:
                rg = self.state.storage.resource_groups[pg.resource_group_id]
                if pg_id in rg.assigned_parity_group_ids:
                    rg.assigned_parity_group_ids.remove(pg_id)

            del self.state.storage.parity_groups[pg_id]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_parity_group",
                "pg_id": pg_id,
                "status": "SUCCESS"
            })

    def execute_create_pool(
        self,
        pool_id: int,
        pool_name: str,
        pool_type: PoolType = PoolType.DP,
        warning_threshold_pct: int = 80,
        depletion_threshold_pct: int = 100,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> StoragePool:
        """Creates a Dynamic Provisioning (HDP) or Thin Image (HTI) storage pool."""
        if pool_id < 0 or pool_id >= HardwareLimits.MAX_STORAGE_POOLS:
            raise PreconditionError(f"Pool ID {pool_id} out of documented range (0..127)")
        if pool_id in self.state.storage.pools:
            raise PreconditionError(f"Pool ID {pool_id} already exists")

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        pool_lock = ResourceKey(ResourceLockType.STORAGE_POOL, str(pool_id))

        with self.lock_manager.hold_locks([sys_lock, pool_lock], session_id, self.clock.current_time):
            pool = StoragePool(
                pool_id=pool_id,
                pool_name=pool_name,
                pool_type=pool_type,
                warning_threshold_pct=warning_threshold_pct,
                depletion_threshold_pct=depletion_threshold_pct,
                status=PoolStatus.NORMAL
            )
            self.state.storage.pools[pool_id] = pool

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "POOL_CREATED",
                "timestamp": self.clock.current_time,
                "pool_id": pool_id,
                "pool_name": pool_name,
                "pool_type": pool_type.value
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_pool",
                "pool_id": pool_id,
                "status": "SUCCESS"
            })
            return pool

    def execute_expand_pool(
        self,
        pool_id: int,
        pool_vol_ldev_ids: List[int],
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> StoragePool:
        """Expands a pool by assigning formatted Pool-VOLs."""
        for ldev_id in pool_vol_ldev_ids:
            StorageDependencyGraph.validate_pool_vol_addition(pool_id, ldev_id, self.state.storage)

        pool_lock = ResourceKey(ResourceLockType.STORAGE_POOL, str(pool_id))
        ldev_locks = [ResourceKey(ResourceLockType.LDEV, f"{l:04X}") for l in pool_vol_ldev_ids]

        with self.lock_manager.hold_locks([pool_lock] + ldev_locks, session_id, self.clock.current_time):
            pool = self.state.storage.pools[pool_id]
            for ldev_id in pool_vol_ldev_ids:
                ldev = self.state.storage.ldevs[ldev_id]
                ldev.is_pool_vol = True
                pool.pool_vols.append(ldev_id)
                pool.total_capacity_bytes += ldev.size_bytes

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "POOL_EXPANDED",
                "timestamp": self.clock.current_time,
                "pool_id": pool_id,
                "total_capacity_bytes": pool.total_capacity_bytes
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "expand_pool",
                "pool_id": pool_id,
                "status": "SUCCESS"
            })
            return pool

    def execute_delete_pool(
        self,
        pool_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a storage pool after validating zero bound DP-VOLs."""
        StorageDependencyGraph.validate_pool_deletion(pool_id, self.state.storage)
        pool = self.state.storage.pools[pool_id]

        pool_lock = ResourceKey(ResourceLockType.STORAGE_POOL, str(pool_id))
        ldev_locks = [ResourceKey(ResourceLockType.LDEV, f"{l:04X}") for l in pool.pool_vols]

        with self.lock_manager.hold_locks([pool_lock] + ldev_locks, session_id, self.clock.current_time):
            for ldev_id in pool.pool_vols:
                if ldev_id in self.state.storage.ldevs:
                    self.state.storage.ldevs[ldev_id].is_pool_vol = False

            del self.state.storage.pools[pool_id]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_pool",
                "pool_id": pool_id,
                "status": "SUCCESS"
            })

    def execute_create_ldev(
        self,
        ldev_id: int,
        size_bytes: int,
        name: str = "",
        pool_id: Optional[int] = None,
        parity_group_id: Optional[str] = None,
        emulation_type: str = "OPEN-V",
        resource_group_id: int = 0,
        clpr_id: int = 0,
        is_formatted: bool = True,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> LogicalDevice:
        """Creates a Logical Device (LDEV) on a Pool (DP-VOL) or Parity Group (Basic LDEV)."""
        if ldev_id < 0 or ldev_id > 65535:
            raise PreconditionError(f"LDEV ID {ldev_id} out of range (0x0000..0xFFFF)")
        if ldev_id in self.state.storage.ldevs:
            raise PreconditionError(f"LDEV ID {ldev_id} (0x{ldev_id:04X}) already exists")
        if len(self.state.storage.ldevs) >= HardwareLimits.MAX_LDEVS:
            raise PreconditionError(f"Maximum system LDEV limit ({HardwareLimits.MAX_LDEVS}) reached")

        if pool_id is None and parity_group_id is None:
            raise PreconditionError("LDEV must be provisioned from either a Pool (DP-VOL) or Parity Group")
        if pool_id is not None and parity_group_id is not None:
            raise PreconditionError("LDEV cannot be simultaneously provisioned from both Pool and Parity Group")

        is_dp = pool_id is not None
        available_cap = 0
        if is_dp:
            if pool_id not in self.state.storage.pools:
                raise ResourceNotFoundError("Storage Pool", str(pool_id))
            available_cap = self.state.storage.pools[pool_id].total_capacity_bytes
        else:
            if parity_group_id not in self.state.storage.parity_groups:
                raise ResourceNotFoundError("Parity Group", str(parity_group_id))
            available_cap = self.state.storage.parity_groups[parity_group_id].available_capacity_bytes

        valid_size = validate_ldev_capacity_request(
            requested_bytes=size_bytes,
            available_pool_or_pg_bytes=available_cap,
            is_dp_vol=is_dp
        )

        rg_lock = ResourceKey(ResourceLockType.RESOURCE_GROUP, str(resource_group_id))
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{ldev_id:04X}")

        with self.lock_manager.hold_locks([rg_lock, ldev_lock], session_id, self.clock.current_time):
            ldev = LogicalDevice(
                ldev_id=ldev_id,
                name=name if name else f"LDEV_{ldev_id:04X}",
                size_bytes=valid_size,
                status=LdevStatus.NML if is_formatted else LdevStatus.UNF,
                emulation_type=emulation_type,
                pool_id=pool_id,
                parity_group_id=parity_group_id,
                is_formatted=is_formatted,
                resource_group_id=resource_group_id,
                clpr_id=clpr_id
            )
            self.state.storage.ldevs[ldev_id] = ldev

            if is_dp:
                self.state.storage.pools[pool_id].bound_ldev_ids.append(ldev_id)
            else:
                pg = self.state.storage.parity_groups[parity_group_id]
                pg.bound_ldev_ids.append(ldev_id)
                pg.available_capacity_bytes = max(0, pg.available_capacity_bytes - valid_size)

            if resource_group_id in self.state.storage.resource_groups:
                rg = self.state.storage.resource_groups[resource_group_id]
                if ldev_id not in rg.assigned_ldev_ids:
                    rg.assigned_ldev_ids.append(ldev_id)

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "LDEV_CREATED",
                "timestamp": self.clock.current_time,
                "ldev_id": ldev_id,
                "size_bytes": valid_size,
                "pool_id": pool_id,
                "parity_group_id": parity_group_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_ldev",
                "ldev_id": f"0x{ldev_id:04X}",
                "status": "SUCCESS"
            })
            return ldev

    def execute_format_ldev(
        self,
        ldev_id: int,
        is_quick_format: bool = True,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> LogicalDevice:
        """Initiates Normal or Quick Format on an LDEV."""
        if ldev_id not in self.state.storage.ldevs:
            raise ResourceNotFoundError("LDEV", f"0x{ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{ldev_id:04X}")

        with self.lock_manager.hold_locks([ldev_lock], session_id, self.clock.current_time):
            ldev = self.state.storage.ldevs[ldev_id]

            if is_quick_format:
                # Quick Format: Immediately marks ready with QIN in background
                ldev.status = LdevStatus.QIN
                ldev.is_formatted = True
                ldev.formatting_progress_pct = 0

                def _complete_quick_format():
                    if ldev_id in self.state.storage.ldevs:
                        l = self.state.storage.ldevs[ldev_id]
                        if l.status == LdevStatus.QIN:
                            l.status = LdevStatus.NML
                            l.formatting_progress_pct = 100

                self.clock.schedule(
                    delay_seconds=5.0,
                    callback=_complete_quick_format,
                    description=f"Quick Format LDEV 0x{ldev_id:04X}"
                )
            else:
                # Normal Format: Sets FMT status, LDEV blocked during format
                ldev.status = LdevStatus.FMT
                ldev.is_formatted = False
                ldev.formatting_progress_pct = 0

                def _complete_normal_format():
                    if ldev_id in self.state.storage.ldevs:
                        l = self.state.storage.ldevs[ldev_id]
                        if l.status == LdevStatus.FMT:
                            l.status = LdevStatus.NML
                            l.is_formatted = True
                            l.formatting_progress_pct = 100

                self.clock.schedule(
                    delay_seconds=15.0,
                    callback=_complete_normal_format,
                    description=f"Normal Format LDEV 0x{ldev_id:04X}"
                )

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "format_ldev",
                "ldev_id": f"0x{ldev_id:04X}",
                "is_quick_format": is_quick_format,
                "status": "SUCCESS"
            })
            return ldev

    def execute_delete_ldev(
        self,
        ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes an LDEV and returns allocated capacity to its substrate."""
        StorageDependencyGraph.validate_ldev_deletion(ldev_id, self.state.storage)
        ldev = self.state.storage.ldevs[ldev_id]

        rg_lock = ResourceKey(ResourceLockType.RESOURCE_GROUP, str(ldev.resource_group_id))
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{ldev_id:04X}")

        with self.lock_manager.hold_locks([rg_lock, ldev_lock], session_id, self.clock.current_time):
            if ldev.pool_id is not None and ldev.pool_id in self.state.storage.pools:
                pool = self.state.storage.pools[ldev.pool_id]
                if ldev_id in pool.bound_ldev_ids:
                    pool.bound_ldev_ids.remove(ldev_id)
            elif ldev.parity_group_id is not None and ldev.parity_group_id in self.state.storage.parity_groups:
                pg = self.state.storage.parity_groups[ldev.parity_group_id]
                if ldev_id in pg.bound_ldev_ids:
                    pg.bound_ldev_ids.remove(ldev_id)
                    pg.available_capacity_bytes += ldev.size_bytes

            if ldev.resource_group_id in self.state.storage.resource_groups:
                rg = self.state.storage.resource_groups[ldev.resource_group_id]
                if ldev_id in rg.assigned_ldev_ids:
                    rg.assigned_ldev_ids.remove(ldev_id)

            del self.state.storage.ldevs[ldev_id]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_ldev",
                "ldev_id": f"0x{ldev_id:04X}",
                "status": "SUCCESS"
            })

    def execute_create_resource_group(
        self,
        resource_group_id: int,
        name: str,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ResourceGroup:
        """Creates a new Resource Group (1..1023)."""
        if resource_group_id < 0 or resource_group_id >= HardwareLimits.MAX_RESOURCE_GROUPS:
            raise PreconditionError(f"Resource Group ID {resource_group_id} out of range (0..1023)")
        if resource_group_id in self.state.storage.resource_groups:
            raise PreconditionError(f"Resource Group ID {resource_group_id} already exists")

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")

        with self.lock_manager.hold_locks([sys_lock], session_id, self.clock.current_time):
            rg = ResourceGroup(resource_group_id=resource_group_id, name=name)
            self.state.storage.resource_groups[resource_group_id] = rg

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_resource_group",
                "resource_group_id": resource_group_id,
                "status": "SUCCESS"
            })
            return rg

    def execute_delete_resource_group(
        self,
        resource_group_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a Resource Group after validating zero assigned resources."""
        StorageDependencyGraph.validate_resource_group_deletion(resource_group_id, self.state.storage)

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        rg_lock = ResourceKey(ResourceLockType.RESOURCE_GROUP, str(resource_group_id))

        with self.lock_manager.hold_locks([sys_lock, rg_lock], session_id, self.clock.current_time):
            del self.state.storage.resource_groups[resource_group_id]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_resource_group",
                "resource_group_id": resource_group_id,
                "status": "SUCCESS"
            })

    def execute_create_vsm(
        self,
        vsm_id: int,
        vsm_name: str,
        virtual_serial_number: int,
        virtual_model: str = "VSP 5600",
        resource_group_ids: Optional[List[int]] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> VirtualStorageMachine:
        """Creates a Virtual Storage Machine (VSM) instance."""
        if vsm_id in self.state.storage.vsms:
            raise PreconditionError(f"VSM ID {vsm_id} already exists")

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")

        with self.lock_manager.hold_locks([sys_lock], session_id, self.clock.current_time):
            vsm = VirtualStorageMachine(
                vsm_id=vsm_id,
                vsm_name=vsm_name,
                virtual_serial_number=virtual_serial_number,
                virtual_model=virtual_model,
                resource_group_ids=list(resource_group_ids) if resource_group_ids else []
            )
            self.state.storage.vsms[vsm_id] = vsm

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_vsm",
                "vsm_id": vsm_id,
                "status": "SUCCESS"
            })
            return vsm

    # -------------------------------------------------------------------------
    # Connectivity & Host Operations Pipeline (Phase 4)
    # -------------------------------------------------------------------------

    def execute_create_host_group(
        self,
        port_id: str,
        host_group_id: int,
        name: str,
        host_mode: str = "00",
        host_mode_options: Optional[List[int]] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> HostGroup:
        """Creates a Host Group on a specified front-end port."""
        validate_host_group_creation(port_id, host_group_id, self.state.connectivity)
        hm = validate_host_mode(host_mode)

        if host_mode_options:
            for hmo in host_mode_options:
                validate_host_mode_option(hmo, hm)

        port_lock = ResourceKey(ResourceLockType.PORT, port_id)
        hg_key = f"{port_id}:{host_group_id}"
        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)

        with self.lock_manager.hold_locks([port_lock, hg_lock], session_id, self.clock.current_time):
            hg = HostGroup(
                host_group_id=host_group_id,
                port_id=port_id,
                name=name,
                host_mode=hm,
                host_mode_options=list(host_mode_options) if host_mode_options else []
            )
            self.state.connectivity.host_groups[hg_key] = hg
            port = self.state.connectivity.ports[port_id]
            if host_group_id not in port.host_group_ids:
                port.host_group_ids.append(host_group_id)

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "HOST_GROUP_CREATED",
                "timestamp": self.clock.current_time,
                "port_id": port_id,
                "host_group_id": host_group_id,
                "name": name,
                "host_mode": hm.value
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_host_group",
                "host_group": hg_key,
                "status": "SUCCESS"
            })
            return hg

    def execute_delete_host_group(
        self,
        port_id: str,
        host_group_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a Host Group after validating zero active LUN mappings."""
        hg_key = f"{port_id}:{host_group_id}"
        if hg_key not in self.state.connectivity.host_groups:
            raise ResourceNotFoundError("Host Group", hg_key)

        hg = self.state.connectivity.host_groups[hg_key]
        if hg.lun_mappings:
            raise PreconditionError(
                f"Cannot delete Host Group '{hg_key}': active LUN mappings exist ({list(hg.lun_mappings.keys())})"
            )
        if hg.registered_initiators:
            raise PreconditionError(
                f"Cannot delete Host Group '{hg_key}': registered initiators exist ({list(hg.registered_initiators)})"
            )

        port_lock = ResourceKey(ResourceLockType.PORT, port_id)
        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)

        with self.lock_manager.hold_locks([port_lock, hg_lock], session_id, self.clock.current_time):
            del self.state.connectivity.host_groups[hg_key]
            if port_id in self.state.connectivity.ports:
                port = self.state.connectivity.ports[port_id]
                if host_group_id in port.host_group_ids:
                    port.host_group_ids.remove(host_group_id)

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_host_group",
                "host_group": hg_key,
                "status": "SUCCESS"
            })

    def execute_register_initiator(
        self,
        port_id: str,
        host_group_id: int,
        initiator_id: str,
        host_id: Optional[str] = None,
        nickname: str = "",
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> HostInitiator:
        """Registers a host initiator (WWPN/IQN) with a Host Group."""
        norm_wwn = validate_initiator_registration(port_id, host_group_id, initiator_id, self.state.connectivity)
        hg_key = f"{port_id}:{host_group_id}"

        port_lock = ResourceKey(ResourceLockType.PORT, port_id)
        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)
        init_lock = ResourceKey(ResourceLockType.INITIATOR, norm_wwn)

        with self.lock_manager.hold_locks([port_lock, hg_lock, init_lock], session_id, self.clock.current_time):
            hg = self.state.connectivity.host_groups[hg_key]
            hg.registered_initiators.append(norm_wwn)

            resolved_host_id = host_id if host_id else f"HOST_{norm_wwn[-6:]}"
            init = HostInitiator(
                initiator_id=norm_wwn,
                host_id=resolved_host_id,
                nickname=nickname,
                is_logged_in=True
            )
            self.state.connectivity.initiators[norm_wwn] = init

            # If host exists in host environment, ensure initiator is listed
            if resolved_host_id in self.state.host.hosts:
                h = self.state.host.hosts[resolved_host_id]
                if norm_wwn not in h.initiator_ids:
                    h.initiator_ids.append(norm_wwn)
            else:
                self.state.host.hosts[resolved_host_id] = Host(
                    host_id=resolved_host_id,
                    name=resolved_host_id,
                    initiator_ids=[norm_wwn]
                )

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "INITIATOR_REGISTERED",
                "timestamp": self.clock.current_time,
                "port_id": port_id,
                "host_group_id": host_group_id,
                "initiator_id": norm_wwn,
                "host_id": resolved_host_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "register_initiator",
                "host_group": hg_key,
                "initiator_id": norm_wwn,
                "status": "SUCCESS"
            })
            return init

    def execute_deregister_initiator(
        self,
        port_id: str,
        host_group_id: int,
        initiator_id: str,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deregisters a host initiator from a Host Group."""
        hg_key = f"{port_id}:{host_group_id}"
        if hg_key not in self.state.connectivity.host_groups:
            raise ResourceNotFoundError("Host Group", hg_key)

        cleaned = initiator_id.replace(":", "").replace("-", "").replace(".", "").strip().upper()
        hg = self.state.connectivity.host_groups[hg_key]
        if cleaned not in hg.registered_initiators:
            raise ResourceNotFoundError("Initiator", cleaned)

        port_lock = ResourceKey(ResourceLockType.PORT, port_id)
        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)
        init_lock = ResourceKey(ResourceLockType.INITIATOR, cleaned)

        with self.lock_manager.hold_locks([port_lock, hg_lock, init_lock], session_id, self.clock.current_time):
            hg.registered_initiators.remove(cleaned)

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "deregister_initiator",
                "host_group": hg_key,
                "initiator_id": cleaned,
                "status": "SUCCESS"
            })

    def execute_set_host_mode(
        self,
        port_id: str,
        host_group_id: int,
        host_mode: str,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> HostGroup:
        """Sets the Host Mode for a Host Group."""
        hg_key = f"{port_id}:{host_group_id}"
        if hg_key not in self.state.connectivity.host_groups:
            raise ResourceNotFoundError("Host Group", hg_key)

        hm = validate_host_mode(host_mode)
        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)

        with self.lock_manager.hold_locks([hg_lock], session_id, self.clock.current_time):
            hg = self.state.connectivity.host_groups[hg_key]
            hg.host_mode = hm

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "set_host_mode",
                "host_group": hg_key,
                "host_mode": hm.value,
                "status": "SUCCESS"
            })
            return hg

    def execute_set_host_mode_option(
        self,
        port_id: str,
        host_group_id: int,
        hmo_id: int,
        enabled: bool = True,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> HostGroup:
        """Enables or disables a Host Mode Option (HMO) on a Host Group."""
        hg_key = f"{port_id}:{host_group_id}"
        if hg_key not in self.state.connectivity.host_groups:
            raise ResourceNotFoundError("Host Group", hg_key)

        hg = self.state.connectivity.host_groups[hg_key]
        if enabled:
            validate_host_mode_option(hmo_id, hg.host_mode)

        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)

        with self.lock_manager.hold_locks([hg_lock], session_id, self.clock.current_time):
            if enabled:
                if hmo_id not in hg.host_mode_options:
                    hg.host_mode_options.append(hmo_id)
            else:
                if hmo_id in hg.host_mode_options:
                    hg.host_mode_options.remove(hmo_id)

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "set_host_mode_option",
                "host_group": hg_key,
                "hmo_id": hmo_id,
                "enabled": enabled,
                "status": "SUCCESS"
            })
            return hg

    def execute_add_lun_mapping(
        self,
        port_id: str,
        host_group_id: int,
        lun_id: int,
        ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> LunMapping:
        """Maps an LDEV to a LUN ID within a Host Group."""
        validate_lun_mapping(port_id, host_group_id, lun_id, ldev_id, self.state.connectivity, self.state.storage)
        hg_key = f"{port_id}:{host_group_id}"

        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{ldev_id:04X}")

        with self.lock_manager.hold_locks([hg_lock, ldev_lock], session_id, self.clock.current_time):
            hg = self.state.connectivity.host_groups[hg_key]
            mapping = LunMapping(
                lun_id=lun_id,
                ldev_id=ldev_id,
                host_group_id=host_group_id,
                port_id=port_id
            )
            hg.lun_mappings[lun_id] = mapping

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "LUN_MAPPED",
                "timestamp": self.clock.current_time,
                "port_id": port_id,
                "host_group_id": host_group_id,
                "lun_id": lun_id,
                "ldev_id": ldev_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "add_lun_mapping",
                "host_group": hg_key,
                "lun_id": lun_id,
                "ldev_id": f"0x{ldev_id:04X}",
                "status": "SUCCESS"
            })
            return mapping

    def execute_delete_lun_mapping(
        self,
        port_id: str,
        host_group_id: int,
        lun_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Unmaps a LUN from a Host Group."""
        hg_key = f"{port_id}:{host_group_id}"
        if hg_key not in self.state.connectivity.host_groups:
            raise ResourceNotFoundError("Host Group", hg_key)

        hg = self.state.connectivity.host_groups[hg_key]
        if lun_id not in hg.lun_mappings:
            raise ResourceNotFoundError("LUN Mapping", f"LUN {lun_id} in {hg_key}")

        mapping = hg.lun_mappings[lun_id]
        ldev_id = mapping.ldev_id

        hg_lock = ResourceKey(ResourceLockType.HOST_GROUP, hg_key)
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{ldev_id:04X}")

        with self.lock_manager.hold_locks([hg_lock, ldev_lock], session_id, self.clock.current_time):
            del hg.lun_mappings[lun_id]

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "LUN_UNMAPPED",
                "timestamp": self.clock.current_time,
                "port_id": port_id,
                "host_group_id": host_group_id,
                "lun_id": lun_id,
                "ldev_id": ldev_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_lun_mapping",
                "host_group": hg_key,
                "lun_id": lun_id,
                "ldev_id": f"0x{ldev_id:04X}",
                "status": "SUCCESS"
            })

    def execute_set_port_state(
        self,
        port_id: str,
        state: PortState,
        caller_interface: str = "SIM_CONTROL",
        session_id: str = "default_admin"
    ) -> FrontEndPort:
        """Sets the operational state of a front-end port (Simulation Fault Control)."""
        if port_id not in self.state.connectivity.ports:
            raise ResourceNotFoundError("Port", port_id)

        port_lock = ResourceKey(ResourceLockType.PORT, port_id)

        with self.lock_manager.hold_locks([port_lock], session_id, self.clock.current_time):
            port = self.state.connectivity.ports[port_id]
            prev_state = port.state.value
            port.state = state

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "PORT_STATE_CHANGED",
                "timestamp": self.clock.current_time,
                "simulation_time": self.clock.current_time,
                "source_component": "connectivity",
                "resource_type": "PORT",
                "resource_id": port_id,
                "port_id": port_id,
                "previous_state": prev_state,
                "new_state": state.value,
                "severity": "WARNING" if state != PortState.NORMAL else "INFO",
                "description": f"Port {port_id} changed state from {prev_state} to {state.value}",
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "set_port_state",
                "port_id": port_id,
                "state": state.value,
                "status": "SUCCESS"
            })
            return port

    def execute_set_path_state(
        self,
        path_id: str,
        state: PathState,
        failure_reason: Optional[str] = None,
        caller_interface: str = "SIM_CONTROL",
        session_id: str = "default_admin"
    ) -> LogicalPath:
        """Sets administrative or failure status on a logical path."""
        path_lock = ResourceKey(ResourceLockType.PATH, path_id)

        with self.lock_manager.hold_locks([path_lock], session_id, self.clock.current_time):
            if path_id in self.state.host.paths:
                p = self.state.host.paths[path_id]
                p.state = state
                p.failure_reason = failure_reason
            else:
                p = LogicalPath(
                    path_id=path_id,
                    host_id="UNKNOWN",
                    initiator_id="UNKNOWN",
                    port_id="UNKNOWN",
                    host_group_id=0,
                    ldev_id=0,
                    lun_id=0,
                    state=state,
                    failure_reason=failure_reason
                )
                self.state.host.paths[path_id] = p

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "PATH_STATE_CHANGED",
                "timestamp": self.clock.current_time,
                "path_id": path_id,
                "state": state.value
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "set_path_state",
                "path_id": path_id,
                "state": state.value,
                "status": "SUCCESS"
            })
            return p

    # -------------------------------------------------------------------------
    # Remote Replication Infrastructure Operations (Phase 5)
    # -------------------------------------------------------------------------

    def execute_add_remote_system(
        self,
        serial_number: int,
        model: str = "VSP 5600",
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> RemoteSystem:
        """Registers a remote partner storage system."""
        if serial_number in self.state.replication.remote_systems:
            raise PreconditionError(f"Remote System with serial {serial_number} already registered")

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        with self.lock_manager.hold_locks([sys_lock], session_id, self.clock.current_time):
            rs = RemoteSystem(serial_number=serial_number, model=model)
            self.state.replication.remote_systems[serial_number] = rs

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "REMOTE_SYSTEM_ADDED",
                "timestamp": self.clock.current_time,
                "serial_number": serial_number,
                "model": model
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "add_remote_system",
                "serial_number": serial_number,
                "status": "SUCCESS"
            })
            return rs

    def execute_add_remote_path_group(
        self,
        remote_serial: int,
        path_group_id: int,
        min_paths: int = 1,
        rio_mih_seconds: int = 15,
        blocked_path_monitoring_seconds: int = 40,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> RemotePathGroup:
        """Configures a Remote Path Group for TC, UR, or GAD replication."""
        if remote_serial not in self.state.replication.remote_systems:
            raise ResourceNotFoundError("Remote System", str(remote_serial))

        rs = self.state.replication.remote_systems[remote_serial]
        if path_group_id in rs.path_groups:
            raise PreconditionError(f"Path Group {path_group_id} already exists for Remote System {remote_serial}")

        rpg_lock = ResourceKey(ResourceLockType.REMOTE_PATH_GROUP, f"{remote_serial}:{path_group_id}")
        with self.lock_manager.hold_locks([rpg_lock], session_id, self.clock.current_time):
            rpg = RemotePathGroup(
                path_group_id=path_group_id,
                remote_system_serial=remote_serial,
                min_paths=min_paths,
                rio_mih_seconds=rio_mih_seconds,
                blocked_path_monitoring_seconds=blocked_path_monitoring_seconds
            )
            rs.path_groups[path_group_id] = rpg

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "REMOTE_PATH_GROUP_ADDED",
                "timestamp": self.clock.current_time,
                "remote_serial": remote_serial,
                "path_group_id": path_group_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "add_remote_path_group",
                "path_group": f"{remote_serial}:{path_group_id}",
                "status": "SUCCESS"
            })
            return rpg

    def execute_add_remote_path(
        self,
        remote_serial: int,
        path_group_id: int,
        local_port_id: str,
        remote_port_id: str,
        rtt_ms: int = 1,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> RemotePath:
        """Adds a physical/logical path link to a Remote Path Group."""
        if remote_serial not in self.state.replication.remote_systems:
            raise ResourceNotFoundError("Remote System", str(remote_serial))

        rs = self.state.replication.remote_systems[remote_serial]
        if path_group_id not in rs.path_groups:
            raise ResourceNotFoundError("Remote Path Group", f"{remote_serial}:{path_group_id}")

        if local_port_id not in self.state.connectivity.ports:
            raise ResourceNotFoundError("Local Port", local_port_id)

        rpg = rs.path_groups[path_group_id]
        if len(rpg.paths) >= 8:
            raise PreconditionError(f"Path Group {path_group_id} has reached maximum 8 paths")

        path_id = f"{local_port_id}:{remote_port_id}"
        if path_id in rpg.paths:
            raise PreconditionError(f"Path {path_id} already exists in Path Group {path_group_id}")

        rpg_lock = ResourceKey(ResourceLockType.REMOTE_PATH_GROUP, f"{remote_serial}:{path_group_id}")
        with self.lock_manager.hold_locks([rpg_lock], session_id, self.clock.current_time):
            rp = RemotePath(
                path_id=path_id,
                local_port_id=local_port_id,
                remote_port_id=remote_port_id,
                status=RemotePathStatus.NORMAL,
                rtt_ms=rtt_ms
            )
            rpg.paths[path_id] = rp

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "REMOTE_PATH_ADDED",
                "timestamp": self.clock.current_time,
                "remote_serial": remote_serial,
                "path_group_id": path_group_id,
                "path_id": path_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "add_remote_path",
                "path_id": path_id,
                "status": "SUCCESS"
            })
            return rp

    def execute_set_remote_path_state(
        self,
        remote_serial: int,
        path_group_id: int,
        path_id: str,
        status: RemotePathStatus,
        caller_interface: str = "SIM_CONTROL",
        session_id: str = "default_admin"
    ) -> RemotePath:
        """Injects status or fault transition on a remote replication path."""
        if remote_serial not in self.state.replication.remote_systems:
            raise ResourceNotFoundError("Remote System", str(remote_serial))

        rs = self.state.replication.remote_systems[remote_serial]
        if path_group_id not in rs.path_groups:
            raise ResourceNotFoundError("Remote Path Group", f"{remote_serial}:{path_group_id}")

        rpg = rs.path_groups[path_group_id]
        if path_id not in rpg.paths:
            raise ResourceNotFoundError("Remote Path", path_id)

        rpg_lock = ResourceKey(ResourceLockType.REMOTE_PATH_GROUP, f"{remote_serial}:{path_group_id}")
        with self.lock_manager.hold_locks([rpg_lock], session_id, self.clock.current_time):
            rp = rpg.paths[path_id]
            rp.status = status

            # Check if active paths fell below minimum threshold for TC / GAD / UR
            active_count = sum(1 for p in rpg.paths.values() if p.status == RemotePathStatus.NORMAL)
            if active_count < rpg.min_paths:
                # Suspend dependent TrueCopy pairs
                for tc_pair in self.state.replication.truecopy_pairs.values():
                    if tc_pair.remote_serial == remote_serial and tc_pair.path_group_id == path_group_id:
                        if tc_pair.pair_status == TcPairStatus.PAIR:
                            tc_pair.pair_status = TcPairStatus.PSUE

                # Suspend dependent GAD pairs
                for gad_pair in self.state.replication.gad_pairs.values():
                    if gad_pair.remote_serial == remote_serial and gad_pair.path_group_id == path_group_id:
                        if gad_pair.pair_status == GadPairStatus.PAIR:
                            gad_pair.pair_status = GadPairStatus.PSUE
                            gad_pair.io_mode = GadIoMode.LOCAL if gad_pair.is_primary else GadIoMode.BLOCK

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "REMOTE_PATH_STATE_CHANGED",
                "timestamp": self.clock.current_time,
                "path_id": path_id,
                "status": status.value
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "set_remote_path_state",
                "path_id": path_id,
                "status": status.value
            })
            return rp

    # -------------------------------------------------------------------------
    # Thin Image Operations (Phase 5)
    # -------------------------------------------------------------------------

    def execute_create_ti_snapshot(
        self,
        pvol_id: int,
        svol_id: int,
        pool_id: int,
        snapshot_id: int,
        group_name: str = "",
        ctg_id: Optional[int] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        """Creates a Thin Image snapshot pair (Copy-on-Write)."""
        validate_ldev_for_replication(pvol_id, self.state.storage, "P-VOL")
        validate_ldev_for_replication(svol_id, self.state.storage, "S-VOL")
        validate_capacity_match(pvol_id, svol_id, self.state.storage)
        validate_ctg_id(ctg_id, ReplicationType.THIN_IMAGE)

        if pool_id not in self.state.storage.pools:
            raise ResourceNotFoundError("Storage Pool", str(pool_id))

        ThinImageEngine.validate_create_snapshot(
            pvol_id=pvol_id,
            svol_id=svol_id,
            pool_id=pool_id,
            snapshot_id=snapshot_id,
            existing_pairs=list(self.state.replication.thinimage_pairs.values()),
            ctg_id=ctg_id
        )

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pvol_id:04X}")
        svol_lock = ResourceKey(ResourceLockType.LDEV, f"{svol_id:04X}")
        pool_lock = ResourceKey(ResourceLockType.STORAGE_POOL, str(pool_id))
        pair_key = f"{pvol_id:04X}:{svol_id:04X}:SNAP{snapshot_id}"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([pool_lock, pvol_lock, svol_lock, pair_lock], session_id, self.clock.current_time):
            pair = ThinImagePair(
                pvol_ldev_id=pvol_id,
                svol_ldev_id=svol_id,
                snapshot_pool_id=pool_id,
                snapshot_id=snapshot_id,
                pair_type=TiPairType.SNAPSHOT,
                pair_status=TiPairStatus.PAIR,
                group_name=group_name,
                ctg_id=ctg_id,
                created_at=self.clock.current_time
            )
            self.state.replication.thinimage_pairs[pair_key] = pair

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TI_SNAPSHOT_CREATED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key,
                "pvol": pvol_id,
                "svol": svol_id,
                "snapshot_id": snapshot_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_ti_snapshot",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_split_ti_snapshot(
        self,
        pvol_id: int,
        snapshot_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        """Splits a Thin Image snapshot (isolating point-in-time image)."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.thinimage_pairs.items():
            if p.pvol_ldev_id == pvol_id and p.snapshot_id == snapshot_id:
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("Thin Image Snapshot", f"P-VOL 0x{pvol_id:04X} SNAP#{snapshot_id}")

        ThinImageEngine.validate_split_snapshot(pair)

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}")
        locks = [pvol_lock]
        if pair.svol_ldev_id is not None:
            locks.append(ResourceKey(ResourceLockType.LDEV, f"{pair.svol_ldev_id:04X}"))
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)
        locks.append(pair_lock)

        with self.lock_manager.hold_locks(locks, session_id, self.clock.current_time):
            pair.pair_status = TiPairStatus.PSUS
            pair.split_at = self.clock.current_time

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TI_SNAPSHOT_SPLIT",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "split_ti_snapshot",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_restore_ti_snapshot(
        self,
        pvol_id: int,
        snapshot_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        """Restores P-VOL from a Thin Image snapshot."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.thinimage_pairs.items():
            if p.pvol_ldev_id == pvol_id and p.snapshot_id == snapshot_id:
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("Thin Image Snapshot", f"P-VOL 0x{pvol_id:04X} SNAP#{snapshot_id}")

        ThinImageEngine.validate_restore_snapshot(pair)

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}")
        locks = [pvol_lock]
        if pair.svol_ldev_id is not None:
            locks.append(ResourceKey(ResourceLockType.LDEV, f"{pair.svol_ldev_id:04X}"))
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)
        locks.append(pair_lock)

        with self.lock_manager.hold_locks(locks, session_id, self.clock.current_time):
            pair.pair_status = TiPairStatus.PAIR

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TI_SNAPSHOT_RESTORED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "restore_ti_snapshot",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_delete_ti_snapshot(
        self,
        pvol_id: int,
        snapshot_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a Thin Image snapshot."""
        pair_key = None
        pair = None
        for k, p in self.state.replication.thinimage_pairs.items():
            if p.pvol_ldev_id == pvol_id and p.snapshot_id == snapshot_id:
                pair_key = k
                pair = p
                break

        if not pair_key:
            raise ResourceNotFoundError("Thin Image Snapshot", f"P-VOL 0x{pvol_id:04X} SNAP#{snapshot_id}")

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}")
        locks = [pvol_lock]
        if pair.svol_ldev_id is not None:
            locks.append(ResourceKey(ResourceLockType.LDEV, f"{pair.svol_ldev_id:04X}"))
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)
        locks.append(pair_lock)

        with self.lock_manager.hold_locks(locks, session_id, self.clock.current_time):
            del self.state.replication.thinimage_pairs[pair_key]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_ti_snapshot",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })

    def execute_create_ti_clone(
        self,
        pvol_id: int,
        svol_id: int,
        pool_id: int,
        snapshot_id: int,
        group_name: str = "",
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        """Creates a Thin Image full-copy clone."""
        validate_ldev_for_replication(pvol_id, self.state.storage, "P-VOL")
        validate_ldev_for_replication(svol_id, self.state.storage, "S-VOL")
        validate_capacity_match(pvol_id, svol_id, self.state.storage)

        if pool_id not in self.state.storage.pools:
            raise ResourceNotFoundError("Storage Pool", str(pool_id))

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pvol_id:04X}")
        svol_lock = ResourceKey(ResourceLockType.LDEV, f"{svol_id:04X}")
        pool_lock = ResourceKey(ResourceLockType.STORAGE_POOL, str(pool_id))
        pair_key = f"{pvol_id:04X}:{svol_id:04X}:CLONE{snapshot_id}"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([pool_lock, pvol_lock, svol_lock, pair_lock], session_id, self.clock.current_time):
            clone = ThinImagePair(
                pvol_ldev_id=pvol_id,
                svol_ldev_id=svol_id,
                snapshot_pool_id=pool_id,
                snapshot_id=snapshot_id,
                pair_type=TiPairType.CLONE,
                pair_status=TiPairStatus.COPY,
                group_name=group_name,
                sync_percentage=0,
                created_at=self.clock.current_time
            )
            self.state.replication.thinimage_pairs[pair_key] = clone

            def _complete_clone():
                if pair_key in self.state.replication.thinimage_pairs:
                    c = self.state.replication.thinimage_pairs[pair_key]
                    c.pair_status = TiPairStatus.PAIR
                    c.sync_percentage = 100

            self.clock.schedule(
                delay_seconds=10.0,
                callback=_complete_clone,
                description=f"TI Clone complete {pair_key}"
            )

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TI_CLONE_CREATED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_ti_clone",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return clone

    # -------------------------------------------------------------------------
    # TrueCopy Operations (Phase 5)
    # -------------------------------------------------------------------------

    def execute_create_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        path_group_id: int,
        fence_level: TcFenceLevel = TcFenceLevel.NEVER,
        copy_pace: TcCopyPace = TcCopyPace.FAST,
        ctg_id: Optional[int] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        """Creates a TrueCopy Synchronous Remote Replication Pair."""
        validate_ldev_for_replication(local_ldev_id, self.state.storage, "P-VOL")
        validate_ctg_id(ctg_id, ReplicationType.TRUECOPY)
        validate_remote_path_group_limits(path_group_id, ReplicationType.TRUECOPY)

        if remote_serial not in self.state.replication.remote_systems:
            raise ResourceNotFoundError("Remote System", str(remote_serial))

        rs = self.state.replication.remote_systems[remote_serial]
        if path_group_id not in rs.path_groups:
            raise ResourceNotFoundError("Remote Path Group", f"{remote_serial}:{path_group_id}")

        rpg = rs.path_groups[path_group_id]
        TrueCopyEngine.validate_paircreate(
            local_ldev_id=local_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=remote_ldev_id,
            path_group=rpg,
            existing_pairs=list(self.state.replication.truecopy_pairs.values()),
            ctg_id=ctg_id
        )

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        rpg_lock = ResourceKey(ResourceLockType.REMOTE_PATH_GROUP, f"{remote_serial}:{path_group_id}")
        pair_key = f"TC:{local_ldev_id:04X}:{remote_serial}:{remote_ldev_id:04X}:P"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([rpg_lock, ldev_lock, pair_lock], session_id, self.clock.current_time):
            tc_pair = TrueCopyPair(
                local_ldev_id=local_ldev_id,
                remote_serial=remote_serial,
                remote_ldev_id=remote_ldev_id,
                path_group_id=path_group_id,
                is_primary=True,
                pair_status=TcPairStatus.COPY,
                fence_level=fence_level,
                copy_pace=copy_pace,
                ctg_id=ctg_id,
                sync_percentage=0,
                created_at=self.clock.current_time
            )
            self.state.replication.truecopy_pairs[pair_key] = tc_pair

            def _complete_tc_initial_copy():
                if pair_key in self.state.replication.truecopy_pairs:
                    p = self.state.replication.truecopy_pairs[pair_key]
                    if p.pair_status == TcPairStatus.COPY:
                        p.pair_status = TcPairStatus.PAIR
                        p.sync_percentage = 100

            self.clock.schedule(
                delay_seconds=10.0,
                callback=_complete_tc_initial_copy,
                description=f"TrueCopy initial sync {pair_key}"
            )

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TC_PAIR_CREATED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key,
                "local_ldev": local_ldev_id,
                "remote_serial": remote_serial,
                "remote_ldev": remote_ldev_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_tc_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return tc_pair

    def execute_split_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: Optional[int] = None,
        remote_ldev_id: Optional[int] = None,
        secondary_write: bool = False,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        """Suspends/Splits a TrueCopy pair."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.truecopy_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                if remote_serial is not None and p.remote_serial != remote_serial:
                    continue
                if remote_ldev_id is not None and p.remote_ldev_id != remote_ldev_id:
                    continue
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("TrueCopy Pair", f"LDEV 0x{local_ldev_id:04X}")

        TrueCopyEngine.validate_pairsplit(pair)

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = TcPairStatus.PSUS
            pair.last_suspended_at = self.clock.current_time

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TC_PAIR_SUSPENDED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "split_tc_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_resync_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: Optional[int] = None,
        remote_ldev_id: Optional[int] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        """Resynchronizes a suspended TrueCopy pair."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.truecopy_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                if remote_serial is not None and p.remote_serial != remote_serial:
                    continue
                if remote_ldev_id is not None and p.remote_ldev_id != remote_ldev_id:
                    continue
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("TrueCopy Pair", f"LDEV 0x{local_ldev_id:04X}")

        rs = self.state.replication.remote_systems[pair.remote_serial]
        rpg = rs.path_groups[pair.path_group_id]
        TrueCopyEngine.validate_pairresync(pair, rpg)

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = TcPairStatus.PAIR
            pair.sync_percentage = 100

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TC_PAIR_RESYNCED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "resync_tc_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_delete_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: Optional[int] = None,
        remote_ldev_id: Optional[int] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a TrueCopy pair."""
        pair_key = None
        for k, p in self.state.replication.truecopy_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                if remote_serial is not None and p.remote_serial != remote_serial:
                    continue
                if remote_ldev_id is not None and p.remote_ldev_id != remote_ldev_id:
                    continue
                pair_key = k
                break

        if not pair_key:
            raise ResourceNotFoundError("TrueCopy Pair", f"LDEV 0x{local_ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            del self.state.replication.truecopy_pairs[pair_key]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_tc_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })

    # -------------------------------------------------------------------------
    # Universal Replicator Operations (Phase 5)
    # -------------------------------------------------------------------------

    def execute_create_ur_journal(
        self,
        journal_id: int,
        is_master: bool = True,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> UrJournal:
        """Creates a Universal Replicator Journal."""
        UniversalReplicatorEngine.validate_create_journal(journal_id, self.state.replication.ur_journals)

        j_lock = ResourceKey(ResourceLockType.JOURNAL, str(journal_id))
        with self.lock_manager.hold_locks([j_lock], session_id, self.clock.current_time):
            journal = UrJournal(
                journal_id=journal_id,
                is_master=is_master,
                status=UrJournalStatus.NORMAL
            )
            self.state.replication.ur_journals[journal_id] = journal

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "UR_JOURNAL_CREATED",
                "timestamp": self.clock.current_time,
                "journal_id": journal_id,
                "is_master": is_master
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_ur_journal",
                "journal_id": journal_id,
                "status": "SUCCESS"
            })
            return journal

    def execute_add_journal_volume(
        self,
        journal_id: int,
        ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> UrJournal:
        """Assigns an LDEV as a dedicated Journal Volume to a Universal Replicator Journal."""
        if journal_id not in self.state.replication.ur_journals:
            raise ResourceNotFoundError("Universal Replicator Journal", str(journal_id))

        validate_ldev_for_replication(ldev_id, self.state.storage, "Journal-VOL")
        ldev = self.state.storage.ldevs[ldev_id]
        if ldev.size_bytes < UniversalReplicatorEngine.MIN_JOURNAL_VOL_SIZE_BYTES:
            raise PreconditionError(
                f"LDEV 0x{ldev_id:04X} ({ldev.size_bytes}B) is smaller than minimum 10 GB required for Journal-VOL"
            )

        j_lock = ResourceKey(ResourceLockType.JOURNAL, str(journal_id))
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{ldev_id:04X}")

        with self.lock_manager.hold_locks([j_lock, ldev_lock], session_id, self.clock.current_time):
            journal = self.state.replication.ur_journals[journal_id]
            if ldev_id in journal.journal_volume_ldevs:
                raise PreconditionError(f"LDEV 0x{ldev_id:04X} is already assigned to Journal {journal_id}")

            journal.journal_volume_ldevs.append(ldev_id)

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "UR_JOURNAL_VOLUME_ADDED",
                "timestamp": self.clock.current_time,
                "journal_id": journal_id,
                "ldev_id": ldev_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "add_journal_volume",
                "journal_id": journal_id,
                "ldev_id": f"0x{ldev_id:04X}",
                "status": "SUCCESS"
            })
            return journal

    def execute_set_journal_thresholds(
        self,
        journal_id: int,
        inflow_control_pct: int = 80,
        restore_warning_pct: int = 80,
        restore_threshold_pct: int = 70,
        overflow_watch_sec: int = 60,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> UrJournal:
        """Configures operational thresholds and data overflow watch for a UR journal."""
        if journal_id not in self.state.replication.ur_journals:
            raise ResourceNotFoundError("Universal Replicator Journal", str(journal_id))

        if not (0 <= overflow_watch_sec <= 600):
            raise PreconditionError(f"Data overflow watch {overflow_watch_sec}s out of range (0..600s)")

        j_lock = ResourceKey(ResourceLockType.JOURNAL, str(journal_id))
        with self.lock_manager.hold_locks([j_lock], session_id, self.clock.current_time):
            journal = self.state.replication.ur_journals[journal_id]
            journal.inflow_control_threshold = inflow_control_pct
            journal.restore_warning_threshold = restore_warning_pct
            journal.restore_threshold = restore_threshold_pct
            journal.data_overflow_watch_seconds = overflow_watch_sec

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "set_journal_thresholds",
                "journal_id": journal_id,
                "status": "SUCCESS"
            })
            return journal

    def execute_create_ur_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        journal_id: int,
        mirror_id: int = 0,
        ctg_id: Optional[int] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        """Creates an Asynchronous Universal Replicator Pair."""
        validate_ldev_for_replication(local_ldev_id, self.state.storage, "P-VOL")
        validate_ctg_id(ctg_id, ReplicationType.UNIVERSAL_REPLICATOR)

        if journal_id not in self.state.replication.ur_journals:
            raise ResourceNotFoundError("Universal Replicator Journal", str(journal_id))

        journal = self.state.replication.ur_journals[journal_id]
        UniversalReplicatorEngine.validate_create_pair(
            local_ldev_id=local_ldev_id,
            journal=journal,
            mirror_id=mirror_id,
            existing_pairs=list(self.state.replication.ur_pairs.values()),
            ctg_id=ctg_id
        )

        j_lock = ResourceKey(ResourceLockType.JOURNAL, str(journal_id))
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_key = f"UR:{local_ldev_id:04X}:J{journal_id}:M{mirror_id}:P"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([j_lock, ldev_lock, pair_lock], session_id, self.clock.current_time):
            ur_pair = UniversalReplicatorPair(
                local_ldev_id=local_ldev_id,
                remote_serial=remote_serial,
                remote_ldev_id=remote_ldev_id,
                journal_id=journal_id,
                mirror_id=mirror_id,
                is_primary=True,
                pair_status=UrPairStatus.COPY,
                ctg_id=ctg_id,
                sync_percentage=0,
                created_at=self.clock.current_time
            )
            self.state.replication.ur_pairs[pair_key] = ur_pair
            journal.data_volume_ldevs.append(local_ldev_id)

            def _complete_ur_initial_copy():
                if pair_key in self.state.replication.ur_pairs:
                    p = self.state.replication.ur_pairs[pair_key]
                    if p.pair_status == UrPairStatus.COPY:
                        p.pair_status = UrPairStatus.PAIR
                        p.sync_percentage = 100

            self.clock.schedule(
                delay_seconds=10.0,
                callback=_complete_ur_initial_copy,
                description=f"UR initial sync {pair_key}"
            )

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "UR_PAIR_CREATED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_ur_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return ur_pair

    def execute_split_ur_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        """Suspends/Splits a Universal Replicator pair."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.ur_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("Universal Replicator Pair", f"LDEV 0x{local_ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = UrPairStatus.PSUS
            pair.last_suspended_at = self.clock.current_time

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "UR_PAIR_SUSPENDED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "split_ur_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_resync_ur_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        """Resynchronizes a suspended Universal Replicator pair."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.ur_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("Universal Replicator Pair", f"LDEV 0x{local_ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = UrPairStatus.PAIR
            pair.sync_percentage = 100

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "UR_PAIR_RESYNCED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "resync_ur_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_delete_ur_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a Universal Replicator pair."""
        pair_key = None
        pair = None
        for k, p in self.state.replication.ur_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                pair_key = k
                pair = p
                break

        if not pair_key:
            raise ResourceNotFoundError("Universal Replicator Pair", f"LDEV 0x{local_ldev_id:04X}")

        j_lock = ResourceKey(ResourceLockType.JOURNAL, str(pair.journal_id))
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([j_lock, ldev_lock, pair_lock], session_id, self.clock.current_time):
            if pair.journal_id in self.state.replication.ur_journals:
                j = self.state.replication.ur_journals[pair.journal_id]
                if local_ldev_id in j.data_volume_ldevs:
                    j.data_volume_ldevs.remove(local_ldev_id)

            del self.state.replication.ur_pairs[pair_key]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_ur_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })

    # -------------------------------------------------------------------------
    # Global-Active Device (GAD) Operations (Phase 5)
    # -------------------------------------------------------------------------

    def execute_create_gad_quorum(
        self,
        quorum_id: int,
        remote_serial: int,
        external_ldev_id: Optional[int] = None,
        read_response_guaranteed_sec: int = 40,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> QuorumDisk:
        """Creates a GAD Quorum Disk configuration."""
        GadEngine.validate_create_quorum(quorum_id, self.state.replication.gad_quorums)

        q_lock = ResourceKey(ResourceLockType.QUORUM_DISK, str(quorum_id))
        with self.lock_manager.hold_locks([q_lock], session_id, self.clock.current_time):
            quorum = QuorumDisk(
                quorum_id=quorum_id,
                remote_serial=remote_serial,
                external_ldev_id=external_ldev_id,
                read_response_guaranteed_sec=read_response_guaranteed_sec,
                status=QuorumDiskStatus.NORMAL,
                last_heartbeat_at=self.clock.current_time
            )
            self.state.replication.gad_quorums[quorum_id] = quorum

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "GAD_QUORUM_CREATED",
                "timestamp": self.clock.current_time,
                "quorum_id": quorum_id,
                "remote_serial": remote_serial
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_gad_quorum",
                "quorum_id": quorum_id,
                "status": "SUCCESS"
            })
            return quorum

    def execute_create_gad_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        quorum_id: int,
        path_group_id: int = 0,
        virtual_ldev_id: Optional[int] = None,
        ctg_id: Optional[int] = None,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> GadPair:
        """Creates a Global-Active Device Active-Active continuous replication pair."""
        validate_ldev_for_replication(local_ldev_id, self.state.storage, "P-VOL")
        validate_ctg_id(ctg_id, ReplicationType.GLOBAL_ACTIVE_DEVICE)

        if quorum_id not in self.state.replication.gad_quorums:
            raise ResourceNotFoundError("GAD Quorum Disk", str(quorum_id))

        if remote_serial not in self.state.replication.remote_systems:
            raise ResourceNotFoundError("Remote System", str(remote_serial))

        rs = self.state.replication.remote_systems[remote_serial]
        if path_group_id not in rs.path_groups:
            raise ResourceNotFoundError("Remote Path Group", f"{remote_serial}:{path_group_id}")

        quorum = self.state.replication.gad_quorums[quorum_id]
        rpg = rs.path_groups[path_group_id]

        GadEngine.validate_create_pair(
            local_ldev_id=local_ldev_id,
            quorum=quorum,
            path_group=rpg,
            existing_pairs=list(self.state.replication.gad_pairs.values()),
            ctg_id=ctg_id
        )

        q_lock = ResourceKey(ResourceLockType.QUORUM_DISK, str(quorum_id))
        rpg_lock = ResourceKey(ResourceLockType.REMOTE_PATH_GROUP, f"{remote_serial}:{path_group_id}")
        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_key = f"GAD:{local_ldev_id:04X}:{remote_serial}:{remote_ldev_id:04X}:Q{quorum_id}:P"
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([q_lock, rpg_lock, ldev_lock, pair_lock], session_id, self.clock.current_time):
            gad_pair = GadPair(
                local_ldev_id=local_ldev_id,
                remote_serial=remote_serial,
                remote_ldev_id=remote_ldev_id,
                quorum_id=quorum_id,
                path_group_id=path_group_id,
                is_primary=True,
                pair_status=GadPairStatus.PAIR,
                io_mode=GadIoMode.MIRROR,
                virtual_ldev_id=virtual_ldev_id if virtual_ldev_id else local_ldev_id,
                ctg_id=ctg_id,
                sync_percentage=100,
                created_at=self.clock.current_time
            )
            self.state.replication.gad_pairs[pair_key] = gad_pair

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "GAD_PAIR_CREATED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key,
                "io_mode": GadIoMode.MIRROR.value
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_gad_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return gad_pair

    def execute_set_gad_io_mode(
        self,
        local_ldev_id: int,
        io_mode: GadIoMode,
        caller_interface: str = "SIM_CONTROL",
        session_id: str = "default_admin"
    ) -> GadPair:
        """Mutates the independent I/O Mode on a GAD Pair."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.gad_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("GAD Pair", f"LDEV 0x{local_ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            pair.io_mode = io_mode

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "GAD_IO_MODE_CHANGED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key,
                "new_io_mode": io_mode.value
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "set_gad_io_mode",
                "pair_id": pair_key,
                "io_mode": io_mode.value,
                "status": "SUCCESS"
            })
            return pair

    def execute_split_gad_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> GadPair:
        """Splits/Suspends a GAD pair (mutates status to PSUS and io_mode to Local)."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.gad_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("GAD Pair", f"LDEV 0x{local_ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = GadPairStatus.PSUS
            pair.io_mode = GadIoMode.LOCAL

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "GAD_PAIR_SUSPENDED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "split_gad_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_resync_gad_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> GadPair:
        """Resynchronizes a suspended GAD pair (restores active-active Mirror I/O mode)."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.gad_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                pair = p
                pair_key = k
                break

        if not pair:
            raise ResourceNotFoundError("GAD Pair", f"LDEV 0x{local_ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            pair.pair_status = GadPairStatus.PAIR
            pair.io_mode = GadIoMode.MIRROR
            pair.sync_percentage = 100

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "GAD_PAIR_RESYNCED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "resync_gad_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_delete_gad_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a GAD pair."""
        pair_key = None
        for k, p in self.state.replication.gad_pairs.items():
            if p.local_ldev_id == local_ldev_id:
                pair_key = k
                break

        if not pair_key:
            raise ResourceNotFoundError("GAD Pair", f"LDEV 0x{local_ldev_id:04X}")

        ldev_lock = ResourceKey(ResourceLockType.LDEV, f"{local_ldev_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([ldev_lock, pair_lock], session_id, self.clock.current_time):
            del self.state.replication.gad_pairs[pair_key]

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_gad_pair",
                "pair_id": pair_key,
                "status": "SUCCESS"
            })

    def execute_gad_quorum_failure(
        self,
        quorum_id: int,
        caller_interface: str = "SIM_CONTROL",
        session_id: str = "default_admin"
    ) -> QuorumDisk:
        """Simulates quorum communication loss and triggers deterministic arbitration."""
        if quorum_id not in self.state.replication.gad_quorums:
            raise ResourceNotFoundError("GAD Quorum Disk", str(quorum_id))

        q_lock = ResourceKey(ResourceLockType.QUORUM_DISK, str(quorum_id))
        with self.lock_manager.hold_locks([q_lock], session_id, self.clock.current_time):
            quorum = self.state.replication.gad_quorums[quorum_id]
            quorum.status = QuorumDiskStatus.COMM_LOST

            for pair in self.state.replication.gad_pairs.values():
                if pair.quorum_id == quorum_id:
                    GadEngine.evaluate_quorum_loss(pair, quorum)

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "GAD_QUORUM_LOST",
                "timestamp": self.clock.current_time,
                "quorum_id": quorum_id
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "gad_quorum_failure",
                "quorum_id": quorum_id,
                "status": "COMM_LOST"
            })
            return quorum

    def execute_delete_ur_journal(
        self,
        journal_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a UR Journal if no active replication pairs reference it."""
        if journal_id not in self.state.replication.ur_journals:
            raise ResourceNotFoundError("UR Journal", str(journal_id))

        # Precondition check: verify no active pairs reference this journal
        for pair in self.state.replication.ur_pairs.values():
            if pair.journal_id == journal_id:
                raise PreconditionError(
                    f"Cannot delete journal {journal_id}: active UR pair references it",
                    ssb1="2E31", ssb2="B9A0"
                )

        j_lock = ResourceKey(ResourceLockType.JOURNAL, str(journal_id))
        with self.lock_manager.hold_locks([j_lock], session_id, self.clock.current_time):
            journal = self.state.replication.ur_journals.pop(journal_id)
            # Release JNL-VOLs back to normal status
            for jvol in getattr(journal, "journal_volume_ldevs", []):
                ldev_id = jvol.ldev_id if hasattr(jvol, "ldev_id") else jvol
                if ldev_id in self.state.storage.ldevs:
                    ldev = self.state.storage.ldevs[ldev_id]
                    ldev.status = LdevStatus.NML

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_ur_journal",
                "journal_id": journal_id,
                "status": "SUCCESS"
            })

    def execute_delete_gad_quorum(
        self,
        quorum_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a GAD Quorum disk if no active GAD pairs reference it."""
        if quorum_id not in self.state.replication.gad_quorums:
            raise ResourceNotFoundError("GAD Quorum Disk", str(quorum_id))

        # Precondition: no active GAD pairs reference this quorum
        for pair in self.state.replication.gad_pairs.values():
            if pair.quorum_id == quorum_id:
                raise PreconditionError(
                    f"Cannot delete Quorum {quorum_id}: active GAD pair references it",
                    ssb1="2E31", ssb2="B9A0"
                )

        q_lock = ResourceKey(ResourceLockType.QUORUM_DISK, str(quorum_id))
        with self.lock_manager.hold_locks([q_lock], session_id, self.clock.current_time):
            del self.state.replication.gad_quorums[quorum_id]
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_gad_quorum",
                "quorum_id": quorum_id,
                "status": "SUCCESS"
            })

    def execute_si_pairswap(
        self,
        pvol_id: int,
        svol_id: int,
        mu_number: int = 0,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        """Swaps P-VOL and S-VOL roles for a ShadowImage pair in PSUS/PSUE status."""
        pair_key = f"{pvol_id}:{mu_number}"
        if pair_key not in self.state.replication.shadowimage_pairs:
            raise ResourceNotFoundError("ShadowImage Pair", pair_key)

        pair = self.state.replication.shadowimage_pairs[pair_key]
        if pair.pair_status not in [SiPairStatus.PSUS, SiPairStatus.PSUE]:
            raise PreconditionError(
                f"Pair '{pair_key}' must be in PSUS or PSUE status to swap roles (currently {pair.pair_status.value})",
                ssb1="2E31", ssb2="B9A0"
            )

        pvol_lock = ResourceKey(ResourceLockType.LDEV, f"{pvol_id:04X}")
        svol_lock = ResourceKey(ResourceLockType.LDEV, f"{svol_id:04X}")
        pair_lock = ResourceKey(ResourceLockType.PAIR, pair_key)

        with self.lock_manager.hold_locks([pvol_lock, svol_lock, pair_lock], session_id, self.clock.current_time):
            # Swap LDEV IDs and update key
            old_pvol = pair.pvol_ldev_id
            old_svol = pair.svol_ldev_id
            pair.pvol_ldev_id = old_svol
            pair.svol_ldev_id = old_pvol

            del self.state.replication.shadowimage_pairs[pair_key]
            new_key = f"{pair.pvol_ldev_id}:{pair.mu_number}"
            for cg in self.state.replication.consistency_groups.values():
                if pair_key in cg.pair_ids:
                    cg.pair_ids.remove(pair_key)
                    if new_key not in cg.pair_ids:
                        cg.pair_ids.append(new_key)
            self.state.replication.shadowimage_pairs[new_key] = pair

            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "si_pairswap",
                "old_key": pair_key,
                "new_key": new_key,
                "status": "SUCCESS"
            })
            return pair

    def execute_tc_takeover(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        swap: bool = False,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        """Executes site takeover for a TrueCopy secondary volume (transitions to SSWS)."""
        pair_key = f"{local_ldev_id}:{remote_serial}:{remote_ldev_id}"
        pair = self.state.replication.truecopy_pairs.get(pair_key)
        if not pair:
            for p in self.state.replication.truecopy_pairs.values():
                if p.local_ldev_id == local_ldev_id and p.remote_serial == remote_serial and p.remote_ldev_id == remote_ldev_id:
                    pair = p
                    break
        if not pair:
            raise ResourceNotFoundError("TrueCopy Pair", pair_key)

        pair.pair_status = TcPairStatus.SSWS

        self.state.audit_journal.append({
            "tx_id": str(uuid.uuid4()),
            "timestamp": self.clock.current_time,
            "interface": caller_interface,
            "session_id": session_id,
            "command": "tc_takeover",
            "pair_id": pair.pair_id,
            "status": "SUCCESS"
        })
        return pair

    def execute_ur_takeover(
        self,
        local_ldev_id: int,
        journal_id: int,
        remote_ldev_id: int,
        swap: bool = False,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        """Executes site takeover for a Universal Replicator pair (converts to SSWS)."""
        pair_key = f"{local_ldev_id}:{journal_id}:{remote_ldev_id}"
        pair = self.state.replication.ur_pairs.get(pair_key)
        if not pair:
            for p in self.state.replication.ur_pairs.values():
                if p.local_ldev_id == local_ldev_id and p.journal_id == journal_id and p.remote_ldev_id == remote_ldev_id:
                    pair = p
                    break
        if not pair:
            raise ResourceNotFoundError("Universal Replicator Pair", pair_key)

        pair.pair_status = UrPairStatus.SSWS

        self.state.audit_journal.append({
            "tx_id": str(uuid.uuid4()),
            "timestamp": self.clock.current_time,
            "interface": caller_interface,
            "session_id": session_id,
            "command": "ur_takeover",
            "pair_id": pair_key,
            "status": "SUCCESS"
        })
        return pair

    def execute_gad_takeover(
        self,
        local_ldev_id: int,
        caller_interface: str = "CCI",
        session_id: str = "default_admin"
    ) -> GadPair:
        """Executes site takeover for a GAD pair (promotes S-VOL to SSWS / Local mode)."""
        pair_key = None
        for k, p in self.state.replication.gad_pairs.items():
            if p.svol_ldev_id == local_ldev_id or p.local_ldev_id == local_ldev_id:
                pair_key = k
                break

        if not pair_key:
            raise ResourceNotFoundError("GAD Pair", f"LDEV 0x{local_ldev_id:04X}")

        pair = self.state.replication.gad_pairs[pair_key]
        pair.pair_status = GadPairStatus.SSWS
        pair.io_mode = GadIoMode.LOCAL

        self.state.audit_journal.append({
            "tx_id": str(uuid.uuid4()),
            "timestamp": self.clock.current_time,
            "interface": caller_interface,
            "session_id": session_id,
            "command": "gad_takeover",
            "pair_id": pair_key,
            "status": "SUCCESS"
        })
        return pair

    # -------------------------------------------------------------------------
    # Local Copy Groups (ShadowImage Consistency Groups) & TI S-VOL / Resync
    # -------------------------------------------------------------------------

    def _find_local_copygroup(self, group_id: str) -> Tuple[Optional[str], Optional[ConsistencyGroup]]:
        if group_id in self.state.replication.consistency_groups:
            return group_id, self.state.replication.consistency_groups[group_id]
        for k, cg in self.state.replication.consistency_groups.items():
            if cg.group_name and cg.group_name == group_id:
                return k, cg
            if str(cg.ctg_id) == str(group_id):
                return k, cg
        return None, None

    def execute_create_local_copygroup(
        self,
        group_name: str,
        ctg_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> Tuple[str, ConsistencyGroup]:
        """Creates a local ShadowImage copy group backed by a ConsistencyGroup."""
        clean_name = (group_name or "").strip()
        if not clean_name:
            raise PreconditionError("copyGroupName cannot be empty")
        validate_ctg_id(ctg_id, ReplicationType.SHADOWIMAGE)

        cg_key = f"SI:{ctg_id}"
        if cg_key in self.state.replication.consistency_groups:
            raise PreconditionError(f"Local copy group for CTG {ctg_id} already exists")
        for existing in self.state.replication.consistency_groups.values():
            if existing.group_name == clean_name and existing.replication_type == ReplicationType.SHADOWIMAGE:
                raise PreconditionError(f"Local copy group named '{clean_name}' already exists")

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        with self.lock_manager.hold_locks([sys_lock], session_id, self.clock.current_time):
            member_ids = [
                k for k, p in self.state.replication.shadowimage_pairs.items()
                if p.group_name == clean_name or (p.ctg_id is not None and p.ctg_id == ctg_id)
            ]
            for mid in member_ids:
                pair = self.state.replication.shadowimage_pairs[mid]
                if not pair.group_name:
                    pair.group_name = clean_name
                if pair.ctg_id is None:
                    pair.ctg_id = ctg_id

            cg = ConsistencyGroup(
                ctg_id=ctg_id,
                replication_type=ReplicationType.SHADOWIMAGE,
                pair_ids=member_ids,
                group_name=clean_name,
            )
            self.state.replication.consistency_groups[cg_key] = cg

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "LOCAL_COPYGROUP_CREATED",
                "timestamp": self.clock.current_time,
                "copy_group_id": cg_key,
                "copy_group_name": clean_name,
                "ctg_id": ctg_id,
                "pair_count": len(member_ids),
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "create_local_copygroup",
                "target": cg_key,
                "status": "SUCCESS",
            })
            return cg_key, cg

    def execute_delete_local_copygroup(
        self,
        group_id: str,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        """Deletes a local copy group if no active ShadowImage pairs remain attached."""
        cg_key, cg = self._find_local_copygroup(group_id)
        if not cg or not cg_key:
            raise ResourceNotFoundError("Local Copy Group", group_id)

        active_members = [
            pid for pid in cg.pair_ids if pid in self.state.replication.shadowimage_pairs
        ]
        if not active_members and cg.group_name:
            active_members = [
                k for k, p in self.state.replication.shadowimage_pairs.items()
                if p.group_name == cg.group_name
            ]
        if active_members:
            raise PreconditionError(
                f"Cannot delete local copy group '{cg.group_name or cg_key}': {len(active_members)} active pair(s) still belong to it ({', '.join(active_members[:5])})"
            )

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        with self.lock_manager.hold_locks([sys_lock], session_id, self.clock.current_time):
            del self.state.replication.consistency_groups[cg_key]
            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "LOCAL_COPYGROUP_DELETED",
                "timestamp": self.clock.current_time,
                "copy_group_id": cg_key,
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_local_copygroup",
                "target": cg_key,
                "status": "SUCCESS",
            })

    def execute_split_local_copygroup(
        self,
        group_id: str,
        split_mode: SiSplitMode = SiSplitMode.STEADY,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> List[ShadowImagePair]:
        """Splits all ShadowImage pairs belonging to a local copy group."""
        cg_key, cg = self._find_local_copygroup(group_id)
        if not cg or not cg_key:
            raise ResourceNotFoundError("Local Copy Group", group_id)

        pairs: List[ShadowImagePair] = []
        seen = set()
        for pid in list(cg.pair_ids):
            if pid in self.state.replication.shadowimage_pairs and pid not in seen:
                pairs.append(self.state.replication.shadowimage_pairs[pid])
                seen.add(pid)
        for k, p in self.state.replication.shadowimage_pairs.items():
            if k not in seen and ((cg.group_name and p.group_name == cg.group_name) or p.ctg_id == cg.ctg_id):
                pairs.append(p)
                seen.add(k)

        if not pairs:
            raise PreconditionError(f"Local copy group '{cg.group_name or cg_key}' has no active pairs to split")

        # Validate all pairs first so partial splits never happen
        for p in pairs:
            ShadowImageEngine.validate_pairsplit(p)

        updated: List[ShadowImagePair] = []
        for p in pairs:
            updated.append(self.execute_si_pairsplit(
                pvol_id=p.pvol_ldev_id,
                svol_id=p.svol_ldev_id,
                mu_number=p.mu_number,
                split_mode=split_mode,
                caller_interface=caller_interface,
                session_id=session_id,
            ))

        self.state.events.append({
            "event_id": str(uuid.uuid4()),
            "event_type": "LOCAL_COPYGROUP_SPLIT",
            "timestamp": self.clock.current_time,
            "copy_group_id": cg_key,
            "split_count": len(updated),
        })
        self.state.audit_journal.append({
            "tx_id": str(uuid.uuid4()),
            "timestamp": self.clock.current_time,
            "interface": caller_interface,
            "session_id": session_id,
            "command": "split_local_copygroup",
            "target": cg_key,
            "status": "SUCCESS",
        })
        return updated

    def execute_resync_ti_snapshot(
        self,
        pvol_id: int,
        snapshot_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        """Resynchronizes a Thin Image snapshot back to PAIR state."""
        pair = None
        pair_key = None
        for k, p in self.state.replication.thinimage_pairs.items():
            if p.pvol_ldev_id == pvol_id and p.snapshot_id == snapshot_id:
                pair = p
                pair_key = k
                break
        if not pair or not pair_key:
            raise ResourceNotFoundError("Thin Image Snapshot", f"P-VOL 0x{pvol_id:04X} SNAP#{snapshot_id}")

        ThinImageEngine.validate_resync_snapshot(pair)

        pool = self.state.storage.pools.get(pair.snapshot_pool_id)
        if pool and pool.status == PoolStatus.DEPLETED:
            raise PreconditionError(
                f"Cannot resync Thin Image snapshot #{snapshot_id}: snapshot pool {pool.pool_id} is DEPLETED"
            )

        locks = [
            ResourceKey(ResourceLockType.STORAGE_POOL, str(pair.snapshot_pool_id)),
            ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}"),
        ]
        if pair.svol_ldev_id is not None:
            locks.append(ResourceKey(ResourceLockType.LDEV, f"{pair.svol_ldev_id:04X}"))
        locks.append(ResourceKey(ResourceLockType.PAIR, pair_key))

        with self.lock_manager.hold_locks(locks, session_id, self.clock.current_time):
            pair.pair_status = TiPairStatus.PAIR
            pair.sync_percentage = 100
            pair.split_at = None

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TI_SNAPSHOT_RESYNCED",
                "timestamp": self.clock.current_time,
                "pair_id": pair_key,
                "snapshot_id": snapshot_id,
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "resync_ti_snapshot",
                "pair_id": pair_key,
                "status": "SUCCESS",
            })
            return pair

    def execute_assign_ti_svol(
        self,
        snapshot_id: int,
        svol_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        """Assigns a compatible S-VOL LDEV to an existing Thin Image snapshot."""
        pair = None
        old_key = None
        for k, p in self.state.replication.thinimage_pairs.items():
            if p.snapshot_id == snapshot_id:
                pair = p
                old_key = k
                break
        if not pair or not old_key:
            raise ResourceNotFoundError("Thin Image Snapshot", f"SNAP#{snapshot_id}")

        validate_ldev_for_replication(svol_id, self.state.storage, "S-VOL")
        validate_capacity_match(pair.pvol_ldev_id, svol_id, self.state.storage)
        ThinImageEngine.validate_assign_svol(
            pair=pair,
            svol_id=svol_id,
            existing_pairs=list(self.state.replication.thinimage_pairs.values()),
        )

        locks = [
            ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}"),
            ResourceKey(ResourceLockType.LDEV, f"{svol_id:04X}"),
            ResourceKey(ResourceLockType.PAIR, old_key),
        ]
        with self.lock_manager.hold_locks(locks, session_id, self.clock.current_time):
            pair.svol_ldev_id = svol_id
            new_key = pair.pair_id
            if new_key != old_key:
                del self.state.replication.thinimage_pairs[old_key]
                self.state.replication.thinimage_pairs[new_key] = pair

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TI_SVOL_ASSIGNED",
                "timestamp": self.clock.current_time,
                "pair_id": new_key,
                "snapshot_id": snapshot_id,
                "svol_ldev_id": svol_id,
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "assign_ti_svol",
                "pair_id": new_key,
                "svol_ldev_id": svol_id,
                "status": "SUCCESS",
            })
            return pair

    def execute_unassign_ti_svol(
        self,
        snapshot_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        """Unassigns the S-VOL from a split Thin Image snapshot."""
        pair = None
        old_key = None
        for k, p in self.state.replication.thinimage_pairs.items():
            if p.snapshot_id == snapshot_id:
                pair = p
                old_key = k
                break
        if not pair or not old_key:
            raise ResourceNotFoundError("Thin Image Snapshot", f"SNAP#{snapshot_id}")

        ThinImageEngine.validate_unassign_svol(pair)
        old_svol = pair.svol_ldev_id

        locks = [
            ResourceKey(ResourceLockType.LDEV, f"{pair.pvol_ldev_id:04X}"),
            ResourceKey(ResourceLockType.LDEV, f"{old_svol:04X}"),
            ResourceKey(ResourceLockType.PAIR, old_key),
        ]
        with self.lock_manager.hold_locks(locks, session_id, self.clock.current_time):
            pair.svol_ldev_id = None
            new_key = pair.pair_id
            if new_key != old_key:
                del self.state.replication.thinimage_pairs[old_key]
                self.state.replication.thinimage_pairs[new_key] = pair

            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "TI_SVOL_UNASSIGNED",
                "timestamp": self.clock.current_time,
                "pair_id": new_key,
                "snapshot_id": snapshot_id,
                "previous_svol_ldev_id": old_svol,
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "unassign_ti_svol",
                "pair_id": new_key,
                "previous_svol_ldev_id": old_svol,
                "status": "SUCCESS",
            })
            return pair

    def execute_delete_remote_system(
        self,
        serial_number: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        """Removes a registered remote storage system if no remote pairs reference it."""
        if serial_number not in self.state.replication.remote_systems:
            raise ResourceNotFoundError("Remote System", str(serial_number))

        tc_refs = [p.pair_id for p in self.state.replication.truecopy_pairs.values() if p.remote_serial == serial_number]
        ur_refs = [p.pair_id for p in self.state.replication.ur_pairs.values() if p.remote_serial == serial_number]
        gad_refs = [p.pair_id for p in self.state.replication.gad_pairs.values() if p.remote_serial == serial_number]
        total_refs = tc_refs + ur_refs + gad_refs
        if total_refs:
            raise PreconditionError(
                f"Cannot delete remote storage system {serial_number}: {len(total_refs)} active remote pair(s) reference it"
            )

        sys_lock = ResourceKey(ResourceLockType.SYSTEM, "900001")
        with self.lock_manager.hold_locks([sys_lock], session_id, self.clock.current_time):
            del self.state.replication.remote_systems[serial_number]
            self.state.events.append({
                "event_id": str(uuid.uuid4()),
                "event_type": "REMOTE_SYSTEM_DELETED",
                "timestamp": self.clock.current_time,
                "serial_number": serial_number,
            })
            self.state.audit_journal.append({
                "tx_id": str(uuid.uuid4()),
                "timestamp": self.clock.current_time,
                "interface": caller_interface,
                "session_id": session_id,
                "command": "delete_remote_system",
                "serial_number": serial_number,
                "status": "SUCCESS",
            })


