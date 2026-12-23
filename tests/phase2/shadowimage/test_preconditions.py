"""ShadowImage Preconditions & Validation Tests.

Validates documented rules from MK-98RD9021-16:
- P-VOL and S-VOL cannot be same LDEV
- Capacity & Emulation equality check
- S-VOL single-assignment rule
- Consistency group ID range (0..127)
- Copy pace range (1..15)
- Non-existent resource resolution
"""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError


def test_pvol_svol_same_ldev_rejection(phase2_env):
    """Verifies that pairing an LDEV with itself is rejected."""
    txn = phase2_env["txn_engine"]
    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0001, mu_number=0)

    assert exc_info.value.ssb1 == "2E31"
    assert exc_info.value.ssb2 == "2331"
    assert "same LDEV" in exc_info.value.message


def test_capacity_mismatch_rejection(phase2_env):
    """Verifies that mismatched volume sizes are rejected with SSB 2331."""
    txn = phase2_env["txn_engine"]
    state = phase2_env["state"]

    # Set S-VOL to 20 GB (P-VOL is 10 GB)
    state.storage.ldevs[0x0002].size_bytes = 20 * 1024 * 1024 * 1024

    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    assert exc_info.value.ssb1 == "2E31"
    assert exc_info.value.ssb2 == "2331"


def test_emulation_mismatch_rejection(phase2_env):
    """Verifies that mismatched emulation types are rejected."""
    txn = phase2_env["txn_engine"]
    state = phase2_env["state"]

    # Set S-VOL emulation to OPEN-3
    state.storage.ldevs[0x0002].emulation_type = "OPEN-3"

    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    assert exc_info.value.ssb1 == "2E31"
    assert exc_info.value.ssb2 == "2331"


def test_svol_already_paired_rejection(phase2_env):
    """Verifies that an LDEV already functioning as an S-VOL cannot be reused as S-VOL in another pair."""
    txn = phase2_env["txn_engine"]

    # Pair P-VOL 1 with S-VOL 2
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    # Attempt to pair P-VOL 3 with S-VOL 2
    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0003, svol_id=0x0002, mu_number=0)

    assert exc_info.value.ssb1 == "2E31"
    assert exc_info.value.ssb2 == "205B"
    assert "already assigned" in exc_info.value.message


def test_nonexistent_ldev_resolution(phase2_env):
    """Verifies that referencing a non-existent LDEV raises ResourceNotFoundError."""
    txn = phase2_env["txn_engine"]

    with pytest.raises(ResourceNotFoundError):
        txn.execute_si_paircreate(pvol_id=0x9999, svol_id=0x0002, mu_number=0)

    with pytest.raises(ResourceNotFoundError):
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x9999, mu_number=0)


def test_ctg_id_out_of_range(phase2_env):
    """Verifies that CTG ID > 127 is rejected for ShadowImage."""
    txn = phase2_env["txn_engine"]
    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, ctg_id=128)
    assert exc_info.value.ssb1 == "2E31"
    assert exc_info.value.ssb2 == "2310"


def test_copy_pace_range_validation(phase2_env):
    """Verifies that copy pace outside 1..15 is rejected."""
    txn = phase2_env["txn_engine"]
    with pytest.raises(PreconditionError):
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=0)

    with pytest.raises(PreconditionError):
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=16)
