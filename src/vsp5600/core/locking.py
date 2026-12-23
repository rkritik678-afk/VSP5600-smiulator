"""Centralized Resource Lock Manager.

Enforces deterministic, deadlock-free hierarchical locking across
all interface adapters (CCI CLI, REST API, Simulation Harness).
"""

from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum
import threading
from typing import Dict, Generator, List, Optional, Set

from vsp5600.core.errors import LockConflictError


class ResourceLockType(str, Enum):
    """Hierarchical lock hierarchy to prevent deadlocks (acquired strictly in this order)."""
    SYSTEM = "1_SYSTEM"
    RESOURCE_GROUP = "2_RESOURCE_GROUP"
    STORAGE_POOL = "3_STORAGE_POOL"
    QUORUM_DISK = "4_QUORUM_DISK"
    JOURNAL = "4A_JOURNAL"
    REMOTE_PATH_GROUP = "5_REMOTE_PATH_GROUP"
    PORT = "5A_PORT"
    HOST_GROUP = "5B_HOST_GROUP"
    INITIATOR = "5C_INITIATOR"
    LDEV = "6_LDEV"
    LUN_MAPPING = "6A_LUN_MAPPING"
    PATH = "6B_PATH"
    PAIR = "7_PAIR"


@dataclass(frozen=True)
class ResourceKey:
    """Canonical lock target identifier."""
    lock_type: ResourceLockType
    resource_id: str

    def __lt__(self, other: "ResourceKey") -> bool:
        # Sort by lock hierarchy first, then lexicographically by resource ID
        if self.lock_type != other.lock_type:
            return self.lock_type.value < other.lock_type.value
        return self.resource_id < other.resource_id


@dataclass
class LockRecord:
    """Active lock holder record."""
    key: ResourceKey
    session_id: str
    acquired_at: float
    description: str = ""


class ResourceLockManager:
    """Authoritative centralized concurrency and lock coordinator."""

    def __init__(self):
        self._mutex = threading.Lock()
        self._active_locks: Dict[ResourceKey, LockRecord] = {}

    def is_locked(self, key: ResourceKey) -> bool:
        """Returns True if the resource is currently locked."""
        with self._mutex:
            return key in self._active_locks

    def get_lock(self, key: ResourceKey) -> Optional[LockRecord]:
        """Returns the active lock record if present."""
        with self._mutex:
            return self._active_locks.get(key)

    def acquire_all(
        self,
        keys: List[ResourceKey],
        session_id: str,
        current_time: float,
        description: str = ""
    ) -> List[ResourceKey]:
        """Acquires a list of locks in strictly sorted hierarchical order.
        
        If any lock cannot be acquired, releases all previously acquired locks in this call.
        """
        # Sort keys to ensure deadlock freedom
        sorted_keys = sorted(set(keys))
        acquired_so_far: List[ResourceKey] = []

        with self._mutex:
            for key in sorted_keys:
                if key in self._active_locks:
                    existing = self._active_locks[key]
                    if existing.session_id != session_id:
                        # Conflict! Roll back all locks acquired in this call
                        for acq_key in acquired_so_far:
                            del self._active_locks[acq_key]
                        raise LockConflictError(
                            f"{key.lock_type.name}:{key.resource_id} (held by session {existing.session_id})"
                        )
                # Register lock
                record = LockRecord(
                    key=key,
                    session_id=session_id,
                    acquired_at=current_time,
                    description=description
                )
                self._active_locks[key] = record
                acquired_so_far.append(key)

        return acquired_so_far

    def release_all(self, keys: List[ResourceKey], session_id: str) -> None:
        """Releases acquired locks held by the session."""
        with self._mutex:
            for key in keys:
                if key in self._active_locks:
                    if self._active_locks[key].session_id == session_id:
                        del self._active_locks[key]

    @contextmanager
    def hold_locks(
        self,
        keys: List[ResourceKey],
        session_id: str,
        current_time: float,
        description: str = ""
    ) -> Generator[List[ResourceKey], None, None]:
        """Context manager for RAII scoped lock acquisition and release."""
        acquired = self.acquire_all(keys, session_id, current_time, description)
        try:
            yield acquired
        finally:
            self.release_all(acquired, session_id)

    def clear_all(self) -> None:
        """Clears all active locks (used during simulation reset)."""
        with self._mutex:
            self._active_locks.clear()


LockManager = ResourceLockManager

