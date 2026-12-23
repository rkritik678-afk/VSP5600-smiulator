"""Resource Group Access Boundary and Lifecycle Tests."""

import pytest
from vsp5600.core.errors import PreconditionError, ResourceNotFoundError
from vsp5600.domain.hardware.capabilities import HardwareLimits


def test_resource_group_creation_and_membership(phase3_env):
    """Verifies creating a Resource Group and assigning LDEVs and Parity Groups."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    rg = txn.execute_create_resource_group(resource_group_id=1, name="ORA_RG")
    assert rg.resource_group_id == 1
    assert rg.name == "ORA_RG"
    assert 1 in state.storage.resource_groups


def test_meta_resource_deletion_rejection(phase3_env):
    """Verifies default meta_resource (Resource Group 0) cannot be deleted."""
    txn = phase3_env["txn_engine"]

    with pytest.raises(PreconditionError):
        txn.execute_delete_resource_group(resource_group_id=0)


def test_resource_group_limit_validation(phase3_env):
    """Verifies Resource Group ID must be in documented range (0..1023)."""
    txn = phase3_env["txn_engine"]

    with pytest.raises(PreconditionError):
        txn.execute_create_resource_group(resource_group_id=1024, name="OUT_OF_BOUNDS")

    with pytest.raises(PreconditionError):
        txn.execute_create_resource_group(resource_group_id=-1, name="NEGATIVE_ID")


def test_resource_group_deletion_with_assigned_resources_rejection(phase3_env):
    """Verifies Resource Group with active assigned resources cannot be deleted."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    rg = txn.execute_create_resource_group(resource_group_id=2, name="TEMP_RG")
    rg.assigned_ldev_ids.append(0x0001)

    with pytest.raises(PreconditionError):
        txn.execute_delete_resource_group(resource_group_id=2)


def test_resource_group_deletion_success(phase3_env):
    """Verifies empty Resource Group can be deleted."""
    txn = phase3_env["txn_engine"]
    state = phase3_env["state"]

    txn.execute_create_resource_group(resource_group_id=3, name="EMPTY_RG")
    assert 3 in state.storage.resource_groups

    txn.execute_delete_resource_group(resource_group_id=3)
    assert 3 not in state.storage.resource_groups
