"""Thin Image (TI) State Machine and Validation Engine.

Authoritative source: Hitachi Thin Image User Guide (MK-98RD9020-16).
"""

from typing import Dict, List, Optional
from vsp5600.core.errors import PreconditionError, SimulatorError
from vsp5600.domain.replication.thinimage.models import ThinImagePair, TiPairStatus, TiPairType


class ThinImageEngine:
    """State machine coordinator and validator for Thin Image operations."""

    MAX_SNAPSHOTS_PER_PVOL = 1024           # MK-98RD9020-16 p. 28
    MAX_SNAPSHOT_GROUPS = 2048              # p. 28
    MAX_PAIRS_PER_GROUP = 8192              # p. 28
    TI_PAGE_SIZE_MB = 42                    # Pool page 42 MB (p. 30)
    TI_METADATA_OVERHEAD_PERCENT = 3        # 3% metadata capacity (p. 30)
    DEFAULT_WARNING_THRESHOLD = 80          # 80% default warning (p. 32)

    @staticmethod
    def validate_create_snapshot(
        pvol_id: int,
        svol_id: int,
        pool_id: int,
        snapshot_id: int,
        existing_pairs: List[ThinImagePair],
        ctg_id: Optional[int] = None
    ) -> None:
        """Validates preconditions for creating a Thin Image snapshot pair."""
        if pvol_id == svol_id:
            raise PreconditionError(
                "P-VOL and S-VOL cannot be the same LDEV",
                ssb1="2E31", ssb2="2331"
            )

        pvol_snapshots = [p for p in existing_pairs if p.pvol_ldev_id == pvol_id]
        if len(pvol_snapshots) >= ThinImageEngine.MAX_SNAPSHOTS_PER_PVOL:
            raise PreconditionError(
                f"P-VOL 0x{pvol_id:04X} has reached the maximum of {ThinImageEngine.MAX_SNAPSHOTS_PER_PVOL} snapshots"
            )

        if any(p.snapshot_id == snapshot_id for p in pvol_snapshots):
            raise PreconditionError(
                f"Snapshot ID {snapshot_id} already exists for P-VOL 0x{pvol_id:04X}"
            )

        if svol_id is not None and any(p.svol_ldev_id == svol_id for p in existing_pairs):
            raise PreconditionError(
                f"Target S-VOL 0x{svol_id:04X} is already assigned to a Thin Image pair"
            )

        if ctg_id is not None and not (0 <= ctg_id <= 2047):
            raise PreconditionError(
                f"Thin Image CTG ID {ctg_id} out of bounds (0..2047)"
            )

    @staticmethod
    def validate_split_snapshot(pair: ThinImagePair) -> None:
        """Validates snapshot split (creating isolated PIT snapshot)."""
        if pair.pair_status != TiPairStatus.PAIR:
            raise PreconditionError(
                f"Cannot split Thin Image pair in status '{pair.pair_status.value}'; must be in PAIR status"
            )

    @staticmethod
    def validate_restore_snapshot(pair: ThinImagePair) -> None:
        """Validates snapshot restore (reverting P-VOL to snapshot state)."""
        if pair.pair_status not in (TiPairStatus.PSUS, TiPairStatus.PAIR):
            raise PreconditionError(
                f"Cannot restore Thin Image snapshot in status '{pair.pair_status.value}'; must be PSUS or PAIR"
            )

    @staticmethod
    def validate_resync_snapshot(pair: ThinImagePair) -> None:
        """Validates snapshot resync (re-establishing PAIR synchronization)."""
        if pair.pair_status not in (TiPairStatus.PSUS, TiPairStatus.PFUS, TiPairStatus.PFUL, TiPairStatus.PSUE):
            raise PreconditionError(
                f"Cannot resync Thin Image snapshot in status '{pair.pair_status.value}'; must be PSUS, PFUS, PFUL, or PSUE"
            )

    @staticmethod
    def validate_assign_svol(
        pair: ThinImagePair,
        svol_id: int,
        existing_pairs: List[ThinImagePair],
    ) -> None:
        """Validates assigning an S-VOL to a Thin Image snapshot."""
        if svol_id == pair.pvol_ldev_id:
            raise PreconditionError(
                "P-VOL and S-VOL cannot be the same LDEV",
                ssb1="2E31", ssb2="2331"
            )
        if pair.svol_ldev_id is not None and pair.svol_ldev_id == svol_id:
            raise PreconditionError(
                f"S-VOL 0x{svol_id:04X} is already assigned to snapshot #{pair.snapshot_id}"
            )
        if pair.svol_ldev_id is not None:
            raise PreconditionError(
                f"Snapshot #{pair.snapshot_id} already has S-VOL 0x{pair.svol_ldev_id:04X} assigned; unassign it first"
            )
        if any(p is not pair and p.svol_ldev_id == svol_id for p in existing_pairs):
            raise PreconditionError(
                f"Target S-VOL 0x{svol_id:04X} is already assigned to another Thin Image pair"
            )

    @staticmethod
    def validate_unassign_svol(pair: ThinImagePair) -> None:
        """Validates unassigning an S-VOL from a Thin Image snapshot."""
        if pair.svol_ldev_id is None:
            raise PreconditionError(
                f"Snapshot #{pair.snapshot_id} has no assigned S-VOL to unassign"
            )
        if pair.pair_status not in (TiPairStatus.PSUS, TiPairStatus.SMPL, TiPairStatus.PSUE, TiPairStatus.PFUS):
            raise PreconditionError(
                f"Cannot unassign S-VOL while snapshot is in status '{pair.pair_status.value}'; split the snapshot to PSUS first"
            )
