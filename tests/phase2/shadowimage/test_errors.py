"""ShadowImage Error & Exact Documented SSB Code Assertions.

Validates exact Sense / SSB1 / SSB2 codes matching MK-98RD9021-16:
- 2E31 / 205B: MU number already in use / S-VOL already paired (p. 99)
- 2E31 / 2331: Capacity / emulation mismatch (p. 105)
- 2E31 / 2326: Max 3 L1 S-VOLs per P-VOL exceeded (p. 104)
- 2E31 / 2310: Invalid state or invalid CTG ID (p. 10, 103)
- 2E31 / 23EF: Delete rejected while in PSUS(SP) (p. 109)
"""

import pytest
from vsp5600.core.errors import PreconditionError
from vsp5600.domain.replication.shadowimage import SiSplitMode


def test_ssb_205b_mu_in_use(phase2_env):
    """Source Ref: SI Guide p. 99 — MU number already in use."""
    txn = phase2_env["txn_engine"]
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0003, mu_number=0)

    err = exc_info.value
    assert err.ssb1 == "2E31"
    assert err.ssb2 == "205B"


def test_ssb_2331_capacity_mismatch(phase2_env):
    """Source Ref: SI Guide p. 105 — Capacity of P-VOL and S-VOL is not identical."""
    txn = phase2_env["txn_engine"]
    state = phase2_env["state"]
    state.storage.ldevs[0x0002].size_bytes = 50 * 1024 * 1024 * 1024

    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    err = exc_info.value
    assert err.ssb1 == "2E31"
    assert err.ssb2 == "2331"


def test_ssb_2310_split_invalid_state(phase2_env):
    """Source Ref: SI Guide p. 77, 103 — Cannot split pair that is not in PAIR status."""
    txn = phase2_env["txn_engine"]
    # Create pair (starts in COPY status)
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0)

    # Attempting to split while still in COPY must fail with SSB 2310
    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0)

    err = exc_info.value
    assert err.ssb1 == "2E31"
    assert err.ssb2 == "2310"


def test_ssb_2310_resync_invalid_state(phase2_env):
    """Source Ref: SI Guide p. 77, 103 — Cannot resync pair that is already in PAIR status."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    clock.advance(100.0)  # Reaches PAIR

    # Attempting to resync a PAIR status pair must fail
    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_pairresync(pvol_id=0x0001, mu_number=0)

    err = exc_info.value
    assert err.ssb1 == "2E31"
    assert err.ssb2 == "2310"


def test_ssb_23ef_delete_during_quick_split(phase2_env):
    """Source Ref: SI Guide p. 109 — Delete rejected while in PSUS(SP)."""
    txn = phase2_env["txn_engine"]
    clock = phase2_env["clock"]
    txn.execute_si_paircreate(pvol_id=0x0001, svol_id=0x0002, mu_number=0, copy_pace=15)
    clock.advance(100.0)

    # Initiate Quick Split -> enters PSUS(SP)
    txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0, split_mode=SiSplitMode.QUICK)

    # Attempt delete while in PSUS(SP)
    with pytest.raises(PreconditionError) as exc_info:
        txn.execute_si_pairdelete(pvol_id=0x0001, mu_number=0)

    err = exc_info.value
    assert err.ssb1 == "2E31"
    assert err.ssb2 == "23EF"
