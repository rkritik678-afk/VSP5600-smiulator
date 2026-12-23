"""Core State Engine Serialization & Integrity Tests."""

from vsp5600.core.state import CanonicalStateTree
from vsp5600.domain.replication.shadowimage import ShadowImagePair, SiPairStatus


def test_state_tree_deterministic_serialization(phase2_env):
    """Verifies that CanonicalStateTree serializes to and deserializes from dictionary and JSON identically."""
    state = phase2_env["state"]

    # Add a sample pair
    pair = ShadowImagePair(
        pvol_ldev_id=0x0001,
        svol_ldev_id=0x0002,
        mu_number=0,
        group_name="TEST_GRP",
        device_name="test_dev",
        pair_status=SiPairStatus.PAIR,
        sync_percentage=100
    )
    state.replication.shadowimage_pairs[pair.pair_id] = pair

    # Serialize to dict and JSON
    state_dict = state.to_dict()
    state_json = state.to_json()

    # Deserialize
    restored_from_dict = CanonicalStateTree.from_dict(state_dict)
    restored_from_json = CanonicalStateTree.from_json(state_json)

    assert restored_from_dict.system.model == "VSP 5600"
    assert restored_from_dict.system.storage_device_id == "900001"
    assert len(restored_from_dict.storage.ldevs) == len(state.storage.ldevs)
    assert len(restored_from_dict.replication.shadowimage_pairs) == 1
    assert restored_from_dict.replication.shadowimage_pairs[pair.pair_id].pair_status == SiPairStatus.PAIR

    # Re-serialization matches exactly
    assert restored_from_dict.to_dict() == state_dict
    assert restored_from_json.to_dict() == state_dict


def test_state_tree_isolated_copies(phase2_env):
    """Verifies that create_snapshot creates deep copy and does not leak mutations."""
    state = phase2_env["state"]
    snapshot = state.create_snapshot()

    # Mutate original state
    state.storage.ldevs[0x0001].name = "MUTATED_NAME"

    # Snapshot remains unmutated
    assert snapshot["storage"]["ldevs"]["1"]["name"] != "MUTATED_NAME"
