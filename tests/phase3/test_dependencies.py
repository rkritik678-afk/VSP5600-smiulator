"""Storage and Hardware Dependency Graph Invariant Tests."""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.storage.dependencies import StorageDependencyGraph


def test_drive_to_parity_group_dependency_validation(phase3_env):
    """Verifies that non-existent or conflicting drives cannot form a Parity Group."""
    state = phase3_env["state"]

    # Non-existent drive
    with pytest.raises(ResourceNotFoundError):
        StorageDependencyGraph.validate_parity_group_creation(
            pg_id="2-1",
            drive_ids=["DRV-NONEXISTENT"],
            hardware=state.hardware,
            storage=state.storage
        )

    # Drive already assigned to PG 1-1
    assigned_drive = state.storage.parity_groups["1-1"].drive_ids[0]
    with pytest.raises(PreconditionError):
        StorageDependencyGraph.validate_parity_group_creation(
            pg_id="2-2",
            drive_ids=[assigned_drive] + [f"DRV-01-{i:02d}" for i in range(7)],
            hardware=state.hardware,
            storage=state.storage
        )


def test_ldev_to_pool_dependency_validation(phase3_env):
    """Verifies referential integrity when binding/unbinding LDEVs and Pools."""
    state = phase3_env["state"]

    # Cannot add non-existent LDEV as pool-VOL
    with pytest.raises(ResourceNotFoundError):
        StorageDependencyGraph.validate_pool_vol_addition(
            pool_id=0,
            ldev_id=0xFFFF,
            storage=state.storage
        )
