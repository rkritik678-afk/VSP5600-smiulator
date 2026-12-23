"""LDEV Formatting and Quick Format Engine Tests."""

import pytest
from vsp5600.domain.storage.models import LdevStatus


def test_quick_format_lifecycle_progression(phase3_env):
    """Verifies Quick Format transitions LDEV to QIN immediately while formatting in background."""
    txn = phase3_env["txn_engine"]
    clock = phase3_env["clock"]
    state = phase3_env["state"]

    # Create unformatted LDEV
    ldev = txn.execute_create_ldev(
        ldev_id=0x0050,
        size_bytes=10 * 1024 * 1024 * 1024,
        pool_id=0,
        is_formatted=False
    )
    assert ldev.status == LdevStatus.UNF
    assert ldev.is_formatted is False

    # Initiate Quick Format
    txn.execute_format_ldev(ldev_id=0x0050, is_quick_format=True)
    assert ldev.status == LdevStatus.QIN
    assert ldev.is_formatted is True  # Instantly usable

    # Advance clock to complete background format
    clock.advance(10.0)
    assert ldev.status == LdevStatus.NML
    assert ldev.formatting_progress_pct == 100


def test_normal_format_lifecycle_progression(phase3_env):
    """Verifies Normal Format transitions LDEV to FMT and blocks usability until complete."""
    txn = phase3_env["txn_engine"]
    clock = phase3_env["clock"]
    state = phase3_env["state"]

    ldev = txn.execute_create_ldev(
        ldev_id=0x0051,
        size_bytes=10 * 1024 * 1024 * 1024,
        pool_id=0,
        is_formatted=False
    )

    txn.execute_format_ldev(ldev_id=0x0051, is_quick_format=False)
    assert ldev.status == LdevStatus.FMT
    assert ldev.is_formatted is False

    clock.advance(20.0)
    assert ldev.status == LdevStatus.NML
    assert ldev.is_formatted is True
