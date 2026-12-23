"""Shared Application Service for Replication Subsystem.

Exposes high-level replication operations directly to CCI and REST adapters,
delegating all state mutations to the authoritative 17-stage TransactionEngine.
"""

from typing import Any, Dict, List, Optional, Tuple

from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.replication.gad.models import (
    GadIoMode,
    GadPair,
    QuorumDisk,
)
from vsp5600.domain.replication.shadowimage import (
    ShadowImagePair,
    SiSplitMode,
)
from vsp5600.domain.replication.thinimage.models import (
    ThinImagePair,
    TiPairType,
)
from vsp5600.domain.replication.truecopy.models import (
    TcCopyPace,
    TcFenceLevel,
    TrueCopyPair,
)
from vsp5600.domain.replication.universal_replicator.models import (
    UniversalReplicatorPair,
    UrJournal,
)


class ReplicationService:
    """Shared Replication Service bridging Adapters and TransactionEngine."""

    def __init__(self, txn_engine: TransactionEngine):
        self.txn_engine = txn_engine

    @property
    def state(self) -> CanonicalStateTree:
        return self.txn_engine.state

    # -------------------------------------------------------------------------
    # ShadowImage Operations
    # -------------------------------------------------------------------------

    def create_si_pair(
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
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        return self.txn_engine.execute_si_paircreate(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=mu_number,
            group_name=group_name,
            device_name=device_name,
            copy_pace=copy_pace,
            split_immediately=split_immediately,
            split_mode=split_mode,
            ctg_id=ctg_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def split_si_pair(
        self,
        pvol_id: int,
        svol_id: int,
        mu_number: int = 0,
        split_mode: SiSplitMode = SiSplitMode.STEADY,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        return self.txn_engine.execute_si_pairsplit(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=mu_number,
            split_mode=split_mode,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def resync_si_pair(
        self,
        pvol_id: int,
        svol_id: int,
        mu_number: int = 0,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        return self.txn_engine.execute_si_pairresync(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=mu_number,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_si_pair(
        self,
        pvol_id: int,
        svol_id: int,
        mu_number: int = 0,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_si_pairdelete(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=mu_number,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def swap_si_pair(
        self,
        pvol_id: int,
        svol_id: int,
        mu_number: int = 0,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ShadowImagePair:
        return self.txn_engine.execute_si_pairswap(
            pvol_id=pvol_id,
            svol_id=svol_id,
            mu_number=mu_number,
            caller_interface=caller_interface,
            session_id=session_id
        )

    # -------------------------------------------------------------------------
    # Thin Image Operations
    # -------------------------------------------------------------------------

    def create_ti_snapshot(
        self,
        pvol_ldev_id: int,
        svol_ldev_id: int,
        pool_id: int,
        snapshot_id: int = 0,
        snapshot_group_name: str = "",
        auto_split: bool = False,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        return self.txn_engine.execute_create_ti_snapshot(
            pvol_id=pvol_ldev_id,
            svol_id=svol_ldev_id,
            pool_id=pool_id,
            snapshot_id=snapshot_id,
            group_name=snapshot_group_name,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def split_ti_snapshot(
        self,
        pvol_ldev_id: int,
        snapshot_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        return self.txn_engine.execute_split_ti_snapshot(
            pvol_id=pvol_ldev_id,
            snapshot_id=snapshot_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def restore_ti_snapshot(
        self,
        pvol_ldev_id: int,
        snapshot_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        return self.txn_engine.execute_restore_ti_snapshot(
            pvol_id=pvol_ldev_id,
            snapshot_id=snapshot_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_ti_snapshot(
        self,
        pvol_ldev_id: int,
        snapshot_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_ti_snapshot(
            pvol_id=pvol_ldev_id,
            snapshot_id=snapshot_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def create_ti_clone(
        self,
        pvol_ldev_id: int,
        svol_ldev_id: int,
        pool_id: int,
        snapshot_id: int = 0,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        return self.txn_engine.execute_create_ti_clone(
            pvol_id=pvol_ldev_id,
            svol_id=svol_ldev_id,
            pool_id=pool_id,
            snapshot_id=snapshot_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def resync_ti_snapshot(
        self,
        pvol_ldev_id: int,
        snapshot_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        return self.txn_engine.execute_resync_ti_snapshot(
            pvol_id=pvol_ldev_id,
            snapshot_id=snapshot_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def assign_ti_svol(
        self,
        snapshot_id: int,
        svol_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        return self.txn_engine.execute_assign_ti_svol(
            snapshot_id=snapshot_id,
            svol_id=svol_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def unassign_ti_svol(
        self,
        snapshot_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> ThinImagePair:
        return self.txn_engine.execute_unassign_ti_svol(
            snapshot_id=snapshot_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    # -------------------------------------------------------------------------
    # Local Copy Group Operations
    # -------------------------------------------------------------------------

    def create_local_copygroup(
        self,
        group_name: str,
        ctg_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ):
        return self.txn_engine.execute_create_local_copygroup(
            group_name=group_name,
            ctg_id=ctg_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_local_copygroup(
        self,
        group_id: str,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_local_copygroup(
            group_id=group_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def split_local_copygroup(
        self,
        group_id: str,
        split_mode: SiSplitMode = SiSplitMode.STEADY,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> List[ShadowImagePair]:
        return self.txn_engine.execute_split_local_copygroup(
            group_id=group_id,
            split_mode=split_mode,
            caller_interface=caller_interface,
            session_id=session_id
        )

    # -------------------------------------------------------------------------
    # Remote Storage System Operations
    # -------------------------------------------------------------------------

    def add_remote_system(
        self,
        serial_number: int,
        model: str = "VSP 5600",
        path_group_id: Optional[int] = None,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ):
        rs = self.txn_engine.execute_add_remote_system(
            serial_number=serial_number,
            model=model,
            caller_interface=caller_interface,
            session_id=session_id
        )
        if path_group_id is not None and path_group_id not in rs.path_groups:
            self.txn_engine.execute_add_remote_path_group(
                remote_serial=serial_number,
                path_group_id=path_group_id,
                min_paths=1,
                caller_interface=caller_interface,
                session_id=session_id
            )
        return rs

    def delete_remote_system(
        self,
        serial_number: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_remote_system(
            serial_number=serial_number,
            caller_interface=caller_interface,
            session_id=session_id
        )

    # -------------------------------------------------------------------------
    # TrueCopy Operations
    # -------------------------------------------------------------------------

    def create_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        path_group_id: int = 0,
        fence_level: TcFenceLevel = TcFenceLevel.DATA,
        copy_pace: int = 3,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        pace = TcCopyPace.FAST if copy_pace >= 3 else TcCopyPace.SLOW
        return self.txn_engine.execute_create_tc_pair(
            local_ldev_id=local_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=remote_ldev_id,
            path_group_id=path_group_id,
            fence_level=fence_level,
            copy_pace=pace,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def split_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        secondary_write: bool = False,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        return self.txn_engine.execute_split_tc_pair(
            local_ldev_id=local_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=remote_ldev_id,
            secondary_write=secondary_write,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def resync_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        return self.txn_engine.execute_resync_tc_pair(
            local_ldev_id=local_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=remote_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_tc_pair(
            local_ldev_id=local_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=remote_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def takeover_tc_pair(
        self,
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        swap: bool = False,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> TrueCopyPair:
        return self.txn_engine.execute_tc_takeover(
            local_ldev_id=local_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=remote_ldev_id,
            swap=swap,
            caller_interface=caller_interface,
            session_id=session_id
        )

    # -------------------------------------------------------------------------
    # Universal Replicator Operations
    # -------------------------------------------------------------------------

    def create_ur_journal(
        self,
        journal_id: int,
        inflow_control: bool = False,
        data_overflow_watch: int = 60,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> UrJournal:
        j = self.txn_engine.execute_create_ur_journal(
            journal_id=journal_id,
            is_master=True,
            caller_interface=caller_interface,
            session_id=session_id
        )
        if inflow_control or data_overflow_watch != 60:
            self.txn_engine.execute_set_journal_thresholds(
                journal_id=journal_id,
                inflow_control_pct=80 if inflow_control else 0,
                overflow_watch_sec=data_overflow_watch,
                caller_interface=caller_interface,
                session_id=session_id
            )
        return j

    def add_journal_volume(
        self,
        journal_id: int,
        ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_add_journal_volume(
            journal_id=journal_id,
            ldev_id=ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def set_journal_thresholds(
        self,
        journal_id: int,
        inflow_control: Optional[bool] = None,
        data_overflow_watch: Optional[int] = None,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> UrJournal:
        inflow_pct = 80 if inflow_control else (0 if inflow_control is False else 80)
        watch_sec = data_overflow_watch if data_overflow_watch is not None else 60
        return self.txn_engine.execute_set_journal_thresholds(
            journal_id=journal_id,
            inflow_control_pct=inflow_pct,
            overflow_watch_sec=watch_sec,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_ur_journal(
        self,
        journal_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_ur_journal(
            journal_id=journal_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def create_ur_pair(
        self,
        local_ldev_id: int,
        journal_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        mirror_id: int = 0,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        return self.txn_engine.execute_create_ur_pair(
            local_ldev_id=local_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=remote_ldev_id,
            journal_id=journal_id,
            mirror_id=mirror_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def split_ur_pair(
        self,
        local_ldev_id: int,
        journal_id: int,
        remote_ldev_id: int,
        flush: bool = True,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        return self.txn_engine.execute_split_ur_pair(
            local_ldev_id=local_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def _get_ur_remote_serial(self, local_ldev: int, jid: int, remote_ldev: int) -> int:
        for p in self.state.replication.ur_pairs.values():
            if p.local_ldev_id == local_ldev and p.journal_id == jid and p.remote_ldev_id == remote_ldev:
                return p.remote_serial
        return 900002

    def resync_ur_pair(
        self,
        local_ldev_id: int,
        journal_id: int,
        remote_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        return self.txn_engine.execute_resync_ur_pair(
            local_ldev_id=local_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_ur_pair(
        self,
        local_ldev_id: int,
        journal_id: int,
        remote_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_ur_pair(
            local_ldev_id=local_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def takeover_ur_pair(
        self,
        local_ldev_id: int,
        journal_id: int,
        remote_ldev_id: int,
        swap: bool = False,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> UniversalReplicatorPair:
        return self.txn_engine.execute_ur_takeover(
            local_ldev_id=local_ldev_id,
            journal_id=journal_id,
            remote_ldev_id=remote_ldev_id,
            swap=swap,
            caller_interface=caller_interface,
            session_id=session_id
        )

    # -------------------------------------------------------------------------
    # Global-Active Device Operations
    # -------------------------------------------------------------------------

    def create_gad_quorum(
        self,
        quorum_id: int,
        remote_serial: int = 900002,
        external_ldev_id: Optional[int] = None,
        timeout_seconds: int = 10,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> QuorumDisk:
        return self.txn_engine.execute_create_gad_quorum(
            quorum_id=quorum_id,
            remote_serial=remote_serial,
            external_ldev_id=external_ldev_id,
            read_response_guaranteed_sec=timeout_seconds,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_gad_quorum(
        self,
        quorum_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_gad_quorum(
            quorum_id=quorum_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def create_gad_pair(
        self,
        pvol_ldev_id: int,
        svol_ldev_id: int,
        quorum_id: int,
        remote_serial: int = 900002,
        ctg_id: Optional[int] = None,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> GadPair:
        return self.txn_engine.execute_create_gad_pair(
            local_ldev_id=pvol_ldev_id,
            remote_serial=remote_serial,
            remote_ldev_id=svol_ldev_id,
            quorum_id=quorum_id,
            path_group_id=0,
            ctg_id=ctg_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def set_gad_io_mode(
        self,
        local_ldev_id: int,
        io_mode: GadIoMode,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> GadPair:
        return self.txn_engine.execute_set_gad_io_mode(
            local_ldev_id=local_ldev_id,
            io_mode=io_mode,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def split_gad_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> GadPair:
        return self.txn_engine.execute_split_gad_pair(
            local_ldev_id=local_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def resync_gad_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> GadPair:
        return self.txn_engine.execute_resync_gad_pair(
            local_ldev_id=local_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def delete_gad_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> None:
        self.txn_engine.execute_delete_gad_pair(
            local_ldev_id=local_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )

    def takeover_gad_pair(
        self,
        local_ldev_id: int,
        caller_interface: str = "REST",
        session_id: str = "default_admin"
    ) -> GadPair:
        return self.txn_engine.execute_gad_takeover(
            local_ldev_id=local_ldev_id,
            caller_interface=caller_interface,
            session_id=session_id
        )
