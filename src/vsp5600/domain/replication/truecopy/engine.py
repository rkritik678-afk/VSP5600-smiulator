"""TrueCopy (TC) State Machine and Validation Engine.

Authoritative source: Hitachi TrueCopy User Guide (MK-98RD9022-08).
"""

from typing import Dict, List, Optional
from vsp5600.core.errors import PreconditionError, SimulatorError
from vsp5600.domain.replication.common.models import RemotePathGroup, RemotePathStatus
from vsp5600.domain.replication.truecopy.models import TcFenceLevel, TcPairStatus, TrueCopyPair


class TrueCopyEngine:
    """State machine coordinator and validator for TrueCopy operations."""

    MAX_REMOTE_SYSTEMS = 64                 # MK-98RD9022-08 p. 22
    MAX_PATH_GROUPS = 64                    # p. 22
    MAX_PATHS_PER_GROUP = 8                 # p. 22
    MAX_PAIRS_PER_CTG = 8192                # p. 24
    MAX_CTGS = 256                          # CTGs 0..255 (p. 24)

    @staticmethod
    def validate_paircreate(
        local_ldev_id: int,
        remote_serial: int,
        remote_ldev_id: int,
        path_group: RemotePathGroup,
        existing_pairs: List[TrueCopyPair],
        ctg_id: Optional[int] = None
    ) -> None:
        """Validates preconditions for TrueCopy paircreate."""
        # 1. Check if local LDEV already in another TC pair
        if any(p.local_ldev_id == local_ldev_id for p in existing_pairs):
            raise PreconditionError(
                f"LDEV 0x{local_ldev_id:04X} is already assigned to a TrueCopy pair",
                ssb1="2E31", ssb2="205B"
            )

        # 2. Check path group health against min_paths
        active_paths = sum(1 for p in path_group.paths.values() if p.status == RemotePathStatus.NORMAL)
        if active_paths < path_group.min_paths:
            raise PreconditionError(
                f"Insufficient active remote paths in Path Group {path_group.path_group_id} "
                f"({active_paths} active < {path_group.min_paths} required)",
                ssb1="2E31", ssb2="2310"
            )

        # 3. Check CTG ID if specified
        if ctg_id is not None and not (0 <= ctg_id <= 255):
            raise PreconditionError(
                f"TrueCopy CTG ID {ctg_id} out of bounds (allowed: 0..255)",
                ssb1="2E31", ssb2="2310"
            )

    @staticmethod
    def validate_pairsplit(pair: TrueCopyPair) -> None:
        """Validates TrueCopy pairsplit (suspending synchronization)."""
        if pair.pair_status not in (TcPairStatus.PAIR, TcPairStatus.COPY):
            raise PreconditionError(
                f"Cannot split TrueCopy pair in status '{pair.pair_status.value}'; must be in PAIR or COPY status",
                ssb1="2E31", ssb2="2310"
            )

    @staticmethod
    def validate_pairresync(pair: TrueCopyPair, path_group: RemotePathGroup) -> None:
        """Validates TrueCopy pairresync."""
        if pair.pair_status not in (TcPairStatus.PSUS, TcPairStatus.SSUS, TcPairStatus.PSUE):
            raise PreconditionError(
                f"Cannot resync TrueCopy pair in status '{pair.pair_status.value}'; must be in PSUS, SSUS, or PSUE",
                ssb1="2E31", ssb2="2310"
            )

        active_paths = sum(1 for p in path_group.paths.values() if p.status == RemotePathStatus.NORMAL)
        if active_paths < path_group.min_paths:
            raise PreconditionError(
                f"Cannot resync pair: insufficient active remote paths ({active_paths} active < {path_group.min_paths} required)",
                ssb1="2E31", ssb2="2310"
            )
