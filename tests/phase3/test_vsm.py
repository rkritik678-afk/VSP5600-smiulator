"""Virtual Storage Machine (VSM) Storage Model Tests."""

import pytest
from vsp5600.core.errors import PreconditionError


def test_vsm_creation_and_resource_group_mapping(phase3_env):
    """Verifies creating a VSM and associating Resource Groups and virtual serial numbers."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    vsm = txn.execute_create_vsm(
        vsm_id=1,
        vsm_name="VIRTUAL_ARRAY_1",
        virtual_serial_number=900002,
        virtual_model="VSP 5600",
        resource_group_ids=[0]
    )

    assert vsm.vsm_id == 1
    assert vsm.vsm_name == "VIRTUAL_ARRAY_1"
    assert vsm.virtual_serial_number == 900002
    assert 1 in state.storage.vsms


def test_vsm_duplicate_id_rejection(phase3_env):
    """Verifies duplicate VSM ID is rejected."""
    txn = phase3_env["txn_engine"]

    with pytest.raises(PreconditionError):
        # VSM 0 exists in default state
        txn.execute_create_vsm(
            vsm_id=0,
            vsm_name="DUPLICATE_VSM",
            virtual_serial_number=900099
        )
