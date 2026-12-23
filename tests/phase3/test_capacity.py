"""Central Capacity Validation and Alignment Tests."""

import pytest
from vsp5600.core.errors import PreconditionError
from vsp5600.domain.storage.capacity import (
    BLOCK_SIZE_BYTES,
    MAX_LDEV_SIZE_BYTES,
    MIN_LDEV_SIZE_BYTES,
    align_capacity_to_block,
    validate_ldev_capacity_request,
)


def test_capacity_block_alignment():
    """Verifies that capacity requests are aligned to 512-byte block boundaries."""
    assert align_capacity_to_block(512) == 512
    assert align_capacity_to_block(513) == 1024
    assert align_capacity_to_block(1000) == 1024


def test_ldev_capacity_minimum_boundary():
    """Verifies minimum LDEV capacity boundary (48 KB / 1 track)."""
    with pytest.raises(PreconditionError):
        validate_ldev_capacity_request(
            requested_bytes=MIN_LDEV_SIZE_BYTES - 1,
            available_pool_or_pg_bytes=10000000,
            is_dp_vol=True
        )

    valid = validate_ldev_capacity_request(
        requested_bytes=MIN_LDEV_SIZE_BYTES,
        available_pool_or_pg_bytes=10000000,
        is_dp_vol=True
    )
    assert valid == MIN_LDEV_SIZE_BYTES


def test_ldev_capacity_maximum_boundary():
    """Verifies maximum LDEV capacity boundary (256 TB for DP-VOL)."""
    with pytest.raises(PreconditionError):
        validate_ldev_capacity_request(
            requested_bytes=MAX_LDEV_SIZE_BYTES + 1,
            available_pool_or_pg_bytes=MAX_LDEV_SIZE_BYTES * 2,
            is_dp_vol=True
        )


def test_basic_ldev_capacity_exhaustion():
    """Verifies that basic LDEVs cannot exceed physical Parity Group available capacity."""
    with pytest.raises(PreconditionError):
        validate_ldev_capacity_request(
            requested_bytes=100 * 1024 * 1024 * 1024,
            available_pool_or_pg_bytes=50 * 1024 * 1024 * 1024,
            is_dp_vol=False
        )
