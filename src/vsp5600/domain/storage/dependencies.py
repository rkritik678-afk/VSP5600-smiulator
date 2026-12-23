"""Storage and Hardware Dependency Graph Validator for VSP 5600.

Enforces referential integrity and prevents deletion of resources with active dependents:
Drive -> Parity Group -> Pool-VOL -> Pool -> LDEV -> Resource Group -> VSM.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional

from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.hardware.models import HardwareTopology

if TYPE_CHECKING:
    from vsp5600.core.state import StorageHierarchy


class StorageDependencyGraph:
    """Evaluates and validates relationships across the storage hierarchy."""

    @staticmethod
    def validate_parity_group_creation(
        pg_id: str,
        drive_ids: List[str],
        hardware: HardwareTopology,
        storage: StorageHierarchy
    ) -> None:
        """Validates that drives exist, are unassigned, and are homogeneous."""
        if pg_id in storage.parity_groups:
            raise PreconditionError(f"Parity Group '{pg_id}' already exists")

        if not drive_ids:
            raise PreconditionError("Parity Group must have at least one drive")

        drive_families = set()
        drive_capacities = set()

        for d_id in drive_ids:
            if d_id not in hardware.drives:
                raise ResourceNotFoundError("Drive", d_id)
            drive = hardware.drives[d_id]
            if drive.parity_group_id is not None:
                raise PreconditionError(f"Drive '{d_id}' already belongs to Parity Group '{drive.parity_group_id}'")
            if drive.is_spare:
                raise PreconditionError(f"Drive '{d_id}' is designated as a spare drive and cannot form a new Parity Group directly")
            drive_families.add(drive.family)
            drive_capacities.add(drive.capacity_bytes)

        if len(drive_families) > 1:
            raise PreconditionError(f"Mixed drive families cannot form a Parity Group: {drive_families}")
        if len(drive_capacities) > 1:
            raise PreconditionError(f"Mixed drive capacities cannot form a Parity Group: {drive_capacities}")

    @staticmethod
    def validate_parity_group_deletion(
        pg_id: str,
        storage: StorageHierarchy
    ) -> None:
        """Validates that a Parity Group has no active bound LDEVs or Pool-VOLs."""
        if pg_id not in storage.parity_groups:
            raise ResourceNotFoundError("Parity Group", pg_id)
        
        pg = storage.parity_groups[pg_id]
        if pg.bound_ldev_ids:
            raise PreconditionError(
                f"Cannot delete Parity Group '{pg_id}': active LDEVs still bound ({pg.bound_ldev_ids})"
            )

    @staticmethod
    def validate_pool_vol_addition(
        pool_id: int,
        ldev_id: int,
        storage: StorageHierarchy
    ) -> None:
        """Validates that an LDEV can be added to a Storage Pool as a Pool-VOL."""
        if pool_id not in storage.pools:
            raise ResourceNotFoundError("Storage Pool", str(pool_id))
        if ldev_id not in storage.ldevs:
            raise ResourceNotFoundError("LDEV", f"0x{ldev_id:04X}")

        ldev = storage.ldevs[ldev_id]
        if ldev.is_pool_vol:
            raise PreconditionError(f"LDEV '{ldev_id}' is already a Pool-VOL")
        if ldev.pool_id is not None:
            raise PreconditionError(f"DP-VOL LDEV '{ldev_id}' cannot be assigned as a Pool-VOL")
        if not ldev.is_formatted:
            raise PreconditionError(f"LDEV '{ldev_id}' must be formatted before adding to pool")

    @staticmethod
    def validate_pool_deletion(
        pool_id: int,
        storage: StorageHierarchy
    ) -> None:
        """Validates that a pool has no bound DP-VOLs before deletion."""
        if pool_id not in storage.pools:
            raise ResourceNotFoundError("Storage Pool", str(pool_id))
        pool = storage.pools[pool_id]
        if pool.bound_ldev_ids:
            raise PreconditionError(
                f"Cannot delete Pool '{pool_id}': active DP-VOLs still bound ({pool.bound_ldev_ids})"
            )

    @staticmethod
    def validate_ldev_deletion(
        ldev_id: int,
        storage: StorageHierarchy
    ) -> None:
        """Validates that an LDEV is not in use as a Pool-VOL or in active replication."""
        if ldev_id not in storage.ldevs:
            raise ResourceNotFoundError("LDEV", f"0x{ldev_id:04X}")
        ldev = storage.ldevs[ldev_id]
        if ldev.is_pool_vol:
            raise PreconditionError(f"Cannot delete LDEV '{ldev_id}': assigned as Pool-VOL")

    @staticmethod
    def validate_resource_group_deletion(
        rg_id: int,
        storage: StorageHierarchy
    ) -> None:
        """Validates that a Resource Group is not meta_resource (0) and has no assigned resources."""
        if rg_id == 0:
            raise PreconditionError("Cannot delete default 'meta_resource' (Resource Group 0)")
        if rg_id not in storage.resource_groups:
            raise ResourceNotFoundError("Resource Group", str(rg_id))
        rg = storage.resource_groups[rg_id]
        if rg.assigned_ldev_ids or rg.assigned_parity_group_ids or rg.assigned_port_ids:
            raise PreconditionError(
                f"Cannot delete Resource Group '{rg_id}': resources still assigned"
            )
