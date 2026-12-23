"""Snapshot Engine with Schema Versioning, Integrity Verification, and Atomic Restore.

Preserves the principle:
- Single authoritative CanonicalStateTree.
- Atomic restore: Validates and prepares before committing to prevent partial array corruption.
- Deterministic cryptographic integrity checksum.
"""

from dataclasses import dataclass, field
import hashlib
import json
from typing import Any, Dict, List, Optional, Union

from vsp5600.core.errors import PreconditionError, SimulatorError
from vsp5600.core.state import CanonicalStateTree


SNAPSHOT_SCHEMA_VERSION = "1.2.0"


@dataclass
class SnapshotMetadata:
    """Metadata attached to a canonical state snapshot."""
    snapshot_id: str
    schema_version: str
    created_at_simulation_time: float
    description: str
    checksum: str
    total_ldevs: int
    total_pools: int
    total_replication_pairs: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "schema_version": self.schema_version,
            "created_at_simulation_time": self.created_at_simulation_time,
            "description": self.description,
            "checksum": self.checksum,
            "total_ldevs": self.total_ldevs,
            "total_pools": self.total_pools,
            "total_replication_pairs": self.total_replication_pairs,
        }


@dataclass
class VersionedSnapshot:
    """Complete versioned, checksum-protected array snapshot."""
    metadata: SnapshotMetadata
    state_payload: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "snapshot_id": self.metadata.snapshot_id,
            "schema_version": self.metadata.schema_version,
            "created_at_simulation_time": self.metadata.created_at_simulation_time,
            "description": self.metadata.description,
            "checksum_sha256": self.metadata.checksum,
            "state_tree": self.state_payload,
            "metadata": self.metadata.to_dict(),
        }

    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]


class SnapshotEngine:
    """Authoritative manager for versioned snapshots and atomic restores."""

    @staticmethod
    def compute_state_hash(state: CanonicalStateTree) -> str:
        """Computes a deterministic SHA-256 state hash for verification and replay matching."""
        state_dict = state.to_dict()
        payload_str = json.dumps(state_dict, sort_keys=True)
        return hashlib.sha256(payload_str.encode("utf-8")).hexdigest()

    @staticmethod
    def create_snapshot(
        state: CanonicalStateTree,
        current_time: float = 0.0,
        snapshot_id: Optional[str] = None,
        description: str = ""
    ) -> Dict[str, Any]:
        """Captures a complete, versioned, checksum-verified snapshot of array state."""
        state_dict = state.to_dict()
        payload_str = json.dumps(state_dict, sort_keys=True)
        checksum = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()

        total_pairs = (
            len(state.replication.shadowimage_pairs) +
            len(state.replication.thinimage_pairs) +
            len(state.replication.truecopy_pairs) +
            len(state.replication.ur_pairs) +
            len(state.replication.gad_pairs)
        )

        sid = snapshot_id or f"SNAP-{int(current_time) if current_time > 0 else '0001'}"

        metadata = SnapshotMetadata(
            snapshot_id=sid,
            schema_version=SNAPSHOT_SCHEMA_VERSION,
            created_at_simulation_time=current_time,
            description=description,
            checksum=checksum,
            total_ldevs=len(state.storage.ldevs),
            total_pools=len(state.storage.pools),
            total_replication_pairs=total_pairs
        )

        return {
            "snapshot_id": sid,
            "schema_version": SNAPSHOT_SCHEMA_VERSION,
            "created_at_simulation_time": current_time,
            "description": description,
            "checksum_sha256": checksum,
            "state_tree": state_dict,
            "metadata": metadata.to_dict(),
        }

    @staticmethod
    def validate_snapshot(snapshot_dict: Dict[str, Any]) -> None:
        """Validates snapshot schema version and SHA-256 integrity checksum."""
        schema = snapshot_dict.get("schema_version")
        if schema != SNAPSHOT_SCHEMA_VERSION:
            raise PreconditionError(
                f"Incompatible snapshot schema version '{schema}'; expected '{SNAPSHOT_SCHEMA_VERSION}'"
            )

        state_payload = snapshot_dict.get("state_tree")
        if state_payload is None:
            state_payload = snapshot_dict.get("state_payload")
        if state_payload is None:
            raise PreconditionError("Malformed snapshot format: missing state_tree payload")

        payload_str = json.dumps(state_payload, sort_keys=True)
        computed_checksum = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
        expected_checksum = snapshot_dict.get("checksum_sha256") or snapshot_dict.get("checksum")

        if expected_checksum != computed_checksum:
            raise PreconditionError(
                f"Integrity checksum mismatch: expected {expected_checksum}, got {computed_checksum}"
            )

    @staticmethod
    def restore_snapshot(
        state_or_target: Union[CanonicalStateTree, Dict[str, Any]],
        snapshot_or_target: Union[CanonicalStateTree, Dict[str, Any]]
    ) -> CanonicalStateTree:
        """Restores canonical state tree from snapshot payload (supports both argument orders)."""
        if isinstance(state_or_target, CanonicalStateTree):
            target_state = state_or_target
            snapshot_data = snapshot_or_target
        else:
            snapshot_data = state_or_target
            target_state = snapshot_or_target

        return SnapshotEngine.atomic_restore(snapshot_data, target_state)

    @staticmethod
    def atomic_restore(
        snapshot_data: Dict[str, Any],
        target_state: CanonicalStateTree
    ) -> CanonicalStateTree:
        """Atomically restores canonical state tree from snapshot payload.
        
        Guarantees that if validation or decoding fails, target_state is unmodified.
        """
        # Step 1: Validate version and integrity
        SnapshotEngine.validate_snapshot(snapshot_data)

        # Step 2: Prepare tentative state
        state_payload = snapshot_data.get("state_tree")
        if state_payload is None:
            state_payload = snapshot_data.get("state_payload")
        restored = CanonicalStateTree.from_dict(state_payload)

        # Step 3: Atomic state replacement
        target_state.system = restored.system
        target_state.storage = restored.storage
        target_state.hardware = restored.hardware
        target_state.connectivity = restored.connectivity
        target_state.host = restored.host
        target_state.replication = restored.replication
        target_state.uvm = restored.uvm
        target_state.audit_journal = list(restored.audit_journal)
        target_state.events = list(restored.events)

        return target_state
