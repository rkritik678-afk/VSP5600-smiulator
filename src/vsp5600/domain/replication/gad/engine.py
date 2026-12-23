"""Global-Active Device (GAD) State Machine and Validation Engine.

Authoritative source: Hitachi Global-Active Device User Guide (MK-98RD9024-19).
"""

from typing import Dict, List, Optional
from vsp5600.core.errors import PreconditionError, SimulatorError
from vsp5600.domain.replication.common.models import RemotePathGroup, RemotePathStatus
from vsp5600.domain.replication.gad.models import (
    GadIoMode,
    GadPair,
    GadPairStatus,
    QuorumDisk,
    QuorumDiskStatus,
)


class GadEngine:
    """State machine coordinator and validator for Global-Active Device operations."""

    MAX_GAD_PAIRS = 65280                   # MK-98RD9024-19 p. 30
    MAX_QUORUM_DISKS = 32                   # Quorum IDs 0..31 (p. 40)
    MAX_PATH_GROUPS = 256                   # Path Groups 0..255 (p. 45)
    MAX_CTGS = 1024                         # CTGs 0..1023 (p. 48)

    @staticmethod
    def validate_create_quorum(
        quorum_id: int,
        existing_quorums: Dict[int, QuorumDisk]
    ) -> None:
        """Validates quorum disk configuration parameters."""
        if not (0 <= quorum_id <= 31):
            raise PreconditionError(
                f"GAD Quorum ID {quorum_id} out of bounds (allowed: 0..31)"
            )
        if quorum_id in existing_quorums:
            raise PreconditionError(
                f"GAD Quorum Disk {quorum_id} already exists"
            )

    @staticmethod
    def validate_create_pair(
        local_ldev_id: int,
        quorum: QuorumDisk,
        path_group: RemotePathGroup,
        existing_pairs: List[GadPair],
        ctg_id: Optional[int] = None
    ) -> None:
        """Validates preconditions for GAD active-active pair creation."""
        if any(p.local_ldev_id == local_ldev_id for p in existing_pairs):
            raise PreconditionError(
                f"LDEV 0x{local_ldev_id:04X} is already paired in Global-Active Device"
            )

        if quorum.status != QuorumDiskStatus.NORMAL:
            raise PreconditionError(
                f"Cannot create GAD pair: Quorum Disk {quorum.quorum_id} is in status '{quorum.status.value}'"
            )

        active_paths = sum(1 for p in path_group.paths.values() if p.status == RemotePathStatus.NORMAL)
        if active_paths < path_group.min_paths:
            raise PreconditionError(
                f"Cannot create GAD pair: insufficient active remote paths ({active_paths} active < {path_group.min_paths} required)"
            )

        if ctg_id is not None and not (0 <= ctg_id <= 1023):
            raise PreconditionError(
                f"GAD CTG ID {ctg_id} out of bounds (allowed: 0..1023)"
            )

    @staticmethod
    def evaluate_quorum_loss(pair: GadPair, quorum: QuorumDisk) -> None:
        """Evaluates pair status and independent I/O mode when quorum heartbeat or communication is lost."""
        if quorum.status in (QuorumDiskStatus.COMM_LOST, QuorumDiskStatus.FAILED):
            if pair.is_primary:
                # Primary wins tiebreak if path still exists; remains Local I/O mode
                pair.pair_status = GadPairStatus.PSUS
                pair.io_mode = GadIoMode.LOCAL
            else:
                # Secondary detects quorum communication loss; transitions to PSUE / Block I/O mode
                pair.pair_status = GadPairStatus.PSUE
                pair.io_mode = GadIoMode.BLOCK
