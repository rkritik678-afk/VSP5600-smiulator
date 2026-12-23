"""Tests for Cross-Product Replication Interoperability.

Authoritative source: GAD User Guide (MK-98RD9024-19 p. 80-95) & Provisioning Guide.
"""

import pytest
from vsp5600.core.errors import PreconditionError
from vsp5600.domain.replication.gad.models import GadIoMode, GadPairStatus
from vsp5600.domain.replication.shadowimage import SiPairStatus


def test_gad_and_si_interoperability(phase5_env):
    """Verifies documented GAD primary volume being used as ShadowImage P-VOL."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]
    clock = phase5_env["clock"]

    # 1. Create GAD Pair on LDEV 0x0001
    txn.execute_create_gad_quorum(quorum_id=0, remote_serial=560002)
    txn.execute_create_gad_pair(
        local_ldev_id=1,
        remote_serial=560002,
        remote_ldev_id=1,
        quorum_id=0,
        path_group_id=0
    )

    # 2. Create ShadowImage Pair on LDEV 0x0001 (P-VOL) -> LDEV 0x0002 (S-VOL)
    si_pair = txn.execute_si_paircreate(pvol_id=1, svol_id=2, mu_number=0)
    assert si_pair.pair_status == SiPairStatus.COPY

    clock.advance(400.0)
    assert state.replication.shadowimage_pairs["0001:0002:MU0"].pair_status == SiPairStatus.PAIR


def test_replication_prohibited_on_command_device(phase5_env):
    """Verifies that an LDEV configured as Command Device cannot be used in replication."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    # Mark LDEV 0x0001 as Command Device
    state.storage.ldevs[1].is_command_device = True

    with pytest.raises(PreconditionError) as exc:
        txn.execute_create_tc_pair(
            local_ldev_id=1,
            remote_serial=560002,
            remote_ldev_id=1,
            path_group_id=0
        )
    assert "Command Device" in str(exc.value)


def test_replication_prohibited_on_pool_volume(phase5_env):
    """Verifies that an LDEV assigned as Pool-VOL cannot be used as replication P-VOL."""
    txn = phase5_env["txn_engine"]
    state = phase5_env["state"]

    state.storage.ldevs[1].is_pool_vol = True

    with pytest.raises(PreconditionError) as exc:
        txn.execute_create_ti_snapshot(
            pvol_id=1,
            svol_id=2,
            pool_id=1,
            snapshot_id=0
        )
    assert "Pool-VOL" in str(exc.value)
