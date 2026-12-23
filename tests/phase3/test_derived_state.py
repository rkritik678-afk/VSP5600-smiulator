"""Derived State & Metric Calculation Tests."""

import pytest
from vsp5600.domain.storage.models import StoragePool


def test_storage_pool_utilization_and_free_capacity():
    """Verifies derived free capacity and utilization percentage calculations."""
    pool = StoragePool(
        pool_id=1,
        pool_name="UTIL_TEST",
        total_capacity_bytes=100 * 1024 * 1024 * 1024,  # 100 GB
        used_capacity_bytes=25 * 1024 * 1024 * 1024     # 25 GB
    )

    assert pool.free_capacity_bytes == 75 * 1024 * 1024 * 1024
    assert pool.utilization_pct == 25.0

    # Empty pool edge case
    empty_pool = StoragePool(pool_id=2, pool_name="EMPTY", total_capacity_bytes=0)
    assert empty_pool.free_capacity_bytes == 0
    assert empty_pool.utilization_pct == 0.0
