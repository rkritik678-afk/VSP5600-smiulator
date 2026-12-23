"""ShadowImage (SI) Domain Model and State Machine.

Implements documented local full-copy replication behavior according to
Hitachi ShadowImage User Guide (MK-98RD9021-16) and CCI Command Reference (MK-90RD7009-76).
"""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Dict, List, Optional, Tuple

from vsp5600.core.errors import PreconditionError, SimulatorError


class SiPairStatus(str, Enum):
    """Documented ShadowImage Pair Statuses (MK-98RD9021-16 p. 76-78)."""
    SMPL = "SMPL"           # Simplex (Unpaired)
    SMPL_PD = "SMPL(PD)"    # Simplex Pending Deletion
    COPY_PD = "COPY(PD)"    # Initial Copy Pending
    COPY = "COPY"           # Synchronizing Initial Copy / Delta Resync
    PAIR = "PAIR"           # Paired / Duplex (Continuous Synchronization)
    COPY_SP = "COPY(SP)"    # Steady Split In Progress (Copying delta before split)
    PSUS_SP = "PSUS(SP)"    # Quick Split In Progress (Differential copy running in background)
    PSUS = "PSUS"           # Split / Suspended (Point-in-time image isolated)
    COPY_RS = "COPY(RS)"    # Resync In Progress (Forward Delta Resync)
    COPY_RS_R = "COPY(RS-R)" # Reverse Restore Copy In Progress (RCPY)
    PSUE = "PSUE"           # Suspended Error / Failure


class SiCopyOperation(str, Enum):
    """Documented ShadowImage Copy Operations."""
    INITIAL_COPY = "Initial_Copy"
    STEADY_SPLIT = "Steady_Split_Copy"
    QUICK_SPLIT = "Quick_Split_Snapshot"
    DELTA_RESYNC = "Delta_Resync"
    QUICK_RESYNC = "Quick_Resync"
    REVERSE_COPY = "Reverse_Copy"
    QUICK_RESTORE = "Quick_Restore"
    IDLE = "Idle"
    NONE = "None"


class SiSplitMode(str, Enum):
    """Split execution mode."""
    STEADY = "steady"       # Normal split: waits for synchronization before isolating S-VOL
    QUICK = "quick"         # Quick split: instantaneous pointer snapshot; delta copied in background


class SiHostAccess(str, Enum):
    """Host I/O Accessibility."""
    READ_WRITE = "Read_Write"
    READ_ONLY = "Read_Only"
    BLOCKED = "Blocked"


@dataclass
class ShadowImagePair:
    """Canonical representation of a ShadowImage Pair relationship."""
    pvol_ldev_id: int
    svol_ldev_id: int
    mu_number: int                          # MU# 0..2 for L1; 1..2 for L2
    group_name: str = ""                    # HORCM group name
    device_name: str = ""                   # HORCM device name
    ctg_id: Optional[int] = None            # Consistency Group ID 0..127
    cascade_layer: str = "L1"               # L1 (Root) or L2 (Node/Leaf)
    pair_status: SiPairStatus = SiPairStatus.COPY
    copy_operation: SiCopyOperation = SiCopyOperation.INITIAL_COPY
    split_mode: SiSplitMode = SiSplitMode.STEADY
    copy_pace: int = 3                      # Documented range 1..15 (default: 3)
    sync_percentage: int = 0                # 0..100%
    host_access_pvol: SiHostAccess = SiHostAccess.READ_WRITE
    host_access_svol: SiHostAccess = SiHostAccess.BLOCKED
    created_at: float = 0.0
    last_split_at: Optional[float] = None
    differential_table_count: int = 1
    pair_table_count: int = 1

    @property
    def pair_id(self) -> str:
        """Canonical key for pair lookup."""
        return f"{self.pvol_ldev_id:04X}:{self.svol_ldev_id:04X}:MU{self.mu_number}"

    @property
    def key(self) -> str:
        """Key for dictionary lookup in state replication table."""
        return f"{self.pvol_ldev_id}_{self.mu_number}"


class ShadowImageEngine:
    """State machine coordinator and validator for ShadowImage operations."""

    MAX_PAIRS_PER_SYSTEM = 32768            # MK-98RD9021-16 p. 10
    MAX_L1_SVOS_PER_PVOL = 3               # MU 0, 1, 2 (p. 9)
    MAX_CTG_ID = 127                       # CTGs 0..127 (p. 10)
    MAX_PAIRS_PER_CTG = 8192               # p. 10
    SLOT_SIZE_KB = 256                     # 256 KB slot size (p. 12)
    SLOTS_PER_DIFF_TABLE = 20448           # p. 12
    MAX_DIFF_TABLES_PER_PAIR_TABLE = 36    # p. 13

    @staticmethod
    def calculate_differential_tables(capacity_bytes: int) -> Tuple[int, int]:
        """Calculates differential tables and pair tables according to documented formulas (p. 12-13).
        
        Diff_Tables = ceil((Capacity_KB / 256) / 20448)
        Pair_Tables = ceil(Diff_Tables / 36)
        """
        capacity_kb = capacity_bytes / 1024.0
        total_slots = capacity_kb / ShadowImageEngine.SLOT_SIZE_KB
        diff_tables = max(1, math.ceil(total_slots / ShadowImageEngine.SLOTS_PER_DIFF_TABLE))
        pair_tables = max(1, math.ceil(diff_tables / ShadowImageEngine.MAX_DIFF_TABLES_PER_PAIR_TABLE))
        return diff_tables, pair_tables

    @staticmethod
    def validate_paircreate(
        pvol_id: int,
        svol_id: int,
        mu_number: int,
        pvol_size_bytes: int,
        svol_size_bytes: int,
        pvol_emulation: str,
        svol_emulation: str,
        existing_pairs: List[ShadowImagePair],
        ctg_id: Optional[int] = None
    ) -> None:
        """Validates preconditions for ShadowImage paircreate."""
        # 1. P-VOL and S-VOL must not be the same LDEV
        if pvol_id == svol_id:
            raise PreconditionError(
                "P-VOL and S-VOL cannot be the same LDEV",
                ssb1="2E31",
                ssb2="2331",
                source_reference="SI Guide p. 105"
            )

        # 2. Capacity and Emulation must match exactly
        if pvol_size_bytes != svol_size_bytes or pvol_emulation != svol_emulation:
            raise PreconditionError(
                f"P-VOL ({pvol_size_bytes}B, {pvol_emulation}) and S-VOL ({svol_size_bytes}B, {svol_emulation}) capacity/emulation mismatch",
                ssb1="2E31",
                ssb2="2331",
                source_reference="SI Guide p. 105"
            )

        # 3. MU number must be in range 0..2 for L1
        if mu_number not in (0, 1, 2):
            raise PreconditionError(
                f"Invalid MU number {mu_number}; must be 0, 1, or 2",
                ssb1="2E31",
                ssb2="205B",
                source_reference="SI Guide p. 99"
            )

        # 4. Check if MU number is already in use on this P-VOL
        pvol_pairs = [p for p in existing_pairs if p.pvol_ldev_id == pvol_id]
        if any(p.mu_number == mu_number for p in pvol_pairs):
            raise PreconditionError(
                f"MU number {mu_number} already in use for P-VOL {pvol_id:04X}",
                ssb1="2E31",
                ssb2="205B",
                source_reference="SI Guide p. 99"
            )

        # 5. Check maximum L1 S-VOLs limit (3 S-VOLs max)
        if len(pvol_pairs) >= ShadowImageEngine.MAX_L1_SVOS_PER_PVOL:
            raise PreconditionError(
                f"P-VOL {pvol_id:04X} already has maximum allowable L1 S-VOLs (3)",
                ssb1="2E31",
                ssb2="2326",
                source_reference="SI Guide p. 104"
            )

        # 6. S-VOL must not already be paired as S-VOL in another pair
        if any(p.svol_ldev_id == svol_id for p in existing_pairs):
            raise PreconditionError(
                f"Target S-VOL {svol_id:04X} is already assigned to another replication pair",
                ssb1="2E31",
                ssb2="205B",
                source_reference="SI Guide p. 99"
            )

        # 7. Check CTG ID if specified
        if ctg_id is not None and (ctg_id < 0 or ctg_id > ShadowImageEngine.MAX_CTG_ID):
            raise PreconditionError(
                f"CTG ID {ctg_id} out of range (0..127)",
                ssb1="2E31",
                ssb2="2310",
                source_reference="SI Guide p. 10"
            )

    @staticmethod
    def validate_pairsplit(pair: ShadowImagePair) -> None:
        """Validates preconditions for ShadowImage pairsplit."""
        if pair.pair_status != SiPairStatus.PAIR:
            raise PreconditionError(
                f"Cannot split pair in status '{pair.pair_status.value}'; pair must be in PAIR status",
                ssb1="2E31",
                ssb2="2310",
                source_reference="SI Guide p. 77, 110"
            )

    @staticmethod
    def validate_pairresync(pair: ShadowImagePair) -> None:
        """Validates preconditions for ShadowImage pairresync."""
        if pair.pair_status not in (SiPairStatus.PSUS, SiPairStatus.PSUE):
            raise PreconditionError(
                f"Cannot resync pair in status '{pair.pair_status.value}'; pair must be in PSUS or PSUE status",
                ssb1="2E31",
                ssb2="2310",
                source_reference="SI Guide p. 77, 110"
            )

    @staticmethod
    def validate_pairdelete(pair: ShadowImagePair) -> None:
        """Validates preconditions for ShadowImage pair deletion (pairsplit -S)."""
        if pair.pair_status == SiPairStatus.PSUS_SP:
            raise PreconditionError(
                "Cannot delete pair while in PSUS(SP) split synchronization",
                ssb1="2E31",
                ssb2="23EF",
                source_reference="SI Guide p. 109"
            )
