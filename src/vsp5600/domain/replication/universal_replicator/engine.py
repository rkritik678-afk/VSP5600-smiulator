"""Universal Replicator (UR) State Machine and Validation Engine.

Authoritative source: Hitachi Universal Replicator User Guide (MK-98RD9023-17).
"""

from typing import Dict, List, Optional
from vsp5600.core.errors import PreconditionError, SimulatorError
from vsp5600.domain.replication.common.models import RemotePathGroup, RemotePathStatus
from vsp5600.domain.replication.universal_replicator.models import (
    UniversalReplicatorPair,
    UrJournal,
    UrJournalStatus,
    UrPairStatus,
)


class UniversalReplicatorEngine:
    """State machine coordinator and validator for Universal Replicator operations."""

    MAX_JOURNALS = 256                      # MK-98RD9023-17 p. 24
    MAX_DATA_VOLUMES_PER_JOURNAL = 16384    # p. 24
    MAX_DATA_VOLUMES_PER_MIRROR = 8192      # p. 24
    MAX_MIRROR_IDS = 4                      # 0..3 (p. 25)
    MIN_JOURNAL_VOL_SIZE_BYTES = 10 * 1024 * 1024 * 1024       # 10 GB min (p. 26)
    MAX_JOURNAL_VOL_SIZE_BYTES = 256 * 1024 * 1024 * 1024 * 1024 # 256 TB max (p. 26)

    @staticmethod
    def validate_create_journal(
        journal_id: int,
        existing_journals: Dict[int, UrJournal]
    ) -> None:
        """Validates journal creation parameters."""
        if not (0 <= journal_id <= 255):
            raise PreconditionError(
                f"Universal Replicator Journal ID {journal_id} out of bounds (allowed: 0..255)"
            )
        if journal_id in existing_journals:
            raise PreconditionError(
                f"Universal Replicator Journal {journal_id} already exists"
            )

    @staticmethod
    def validate_create_pair(
        local_ldev_id: int,
        journal: UrJournal,
        mirror_id: int,
        existing_pairs: List[UniversalReplicatorPair],
        ctg_id: Optional[int] = None
    ) -> None:
        """Validates UR pair creation preconditions."""
        if not journal.journal_volume_ldevs:
            raise PreconditionError(
                f"Cannot create UR pair: Journal {journal.journal_id} has no assigned Journal Volumes"
            )

        if not (0 <= mirror_id <= 3):
            raise PreconditionError(
                f"Invalid mirror ID {mirror_id}; must be 0..3"
            )

        if any(p.local_ldev_id == local_ldev_id for p in existing_pairs):
            raise PreconditionError(
                f"LDEV 0x{local_ldev_id:04X} is already paired in Universal Replicator"
            )

        if len(journal.data_volume_ldevs) >= UniversalReplicatorEngine.MAX_DATA_VOLUMES_PER_JOURNAL:
            raise PreconditionError(
                f"Journal {journal.journal_id} has reached the maximum of {UniversalReplicatorEngine.MAX_DATA_VOLUMES_PER_JOURNAL} data volumes"
            )

        if ctg_id is not None and not (0 <= ctg_id <= 255):
            raise PreconditionError(
                f"Universal Replicator CTG ID {ctg_id} out of bounds (allowed: 0..255)"
            )

    @staticmethod
    def evaluate_journal_threshold(journal: UrJournal) -> UrJournalStatus:
        """Evaluates journal operational status from fill level percentage."""
        if journal.usage_percentage >= 100:
            return UrJournalStatus.HALTED
        if journal.usage_percentage >= journal.inflow_control_threshold:
            return UrJournalStatus.HOLD
        return UrJournalStatus.NORMAL
