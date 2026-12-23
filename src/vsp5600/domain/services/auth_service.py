"""Authentication, Authorization, and Session Management Service for VSP 5600.

Provides session lifecycle, token generation, role verification, and enforces
the documented 64-session limit for REST interfaces and CCI raidcom -login.
"""

from dataclasses import dataclass, field
import hashlib
import hmac
import os
import secrets
import time
from typing import Dict, List, Optional

from vsp5600.core.errors import (
    AuthenticationError,
    AuthorizationError,
    PreconditionError,
    SimulatorError,
)


@dataclass
class UserAccount:
    """User account model for simulator authentication."""
    username: str
    password_hash: str
    user_groups: List[str] = field(default_factory=lambda: ["Storage Administrator (Provisioning)"])
    is_locked: bool = False
    is_builtin: bool = True


@dataclass
class SessionRecord:
    """Active session metadata."""
    session_id: str
    token: str
    username: str
    interface: str  # "REST" or "CCI"
    created_at: float
    last_accessed_at: float
    timeout_seconds: float = 1800.0  # 30 min default
    is_valid: bool = True


class AuthService:
    """Authoritative Authentication & Session Service."""

    MAX_REST_SESSIONS: int = 64  # Documented maximum concurrent REST sessions
    _DEFAULT_HASH_CACHE: Dict[tuple, str] = {}

    def __init__(self):
        self._users: Dict[str, UserAccount] = {}
        self._sessions: Dict[str, SessionRecord] = {}
        self._session_counter: int = 1000
        self._init_default_users()

    def _init_default_users(self):
        """Initializes default built-in user accounts with optional env var overrides."""
        defaults = [
            ("admin", os.environ.get("VSP_ADMIN_PASSWORD", "raid"), ["Administrator", "Storage Administrator (Provisioning)"]),
            ("storage_admin", os.environ.get("VSP_STORAGE_ADMIN_PASSWORD", "storage"), ["Storage Administrator (Provisioning)"]),
            ("view_admin", os.environ.get("VSP_VIEW_ADMIN_PASSWORD", "view"), ["Storage Administrator (View Only)"]),
            ("security_admin", os.environ.get("VSP_SECURITY_ADMIN_PASSWORD", "security"), ["Security Administrator (View & Modify)"]),
        ]
        for username, pw, groups in defaults:
            cache_key = (username, pw)
            pw_hash = self._DEFAULT_HASH_CACHE.get(cache_key)
            if pw_hash is None:
                pw_hash = self._hash_password(pw)
                self._DEFAULT_HASH_CACHE[cache_key] = pw_hash
            self._users[username] = UserAccount(
                username=username,
                password_hash=pw_hash,
                user_groups=groups,
                is_builtin=True,
            )

    @staticmethod
    def _hash_password(password: str, salt: Optional[str] = None) -> str:
        salt_hex = salt or secrets.token_hex(16)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 100_000)
        return f"pbkdf2_sha256${salt_hex}${dk.hex()}"

    @staticmethod
    def _verify_password(password: str, stored_hash: str) -> bool:
        if stored_hash.startswith("pbkdf2_sha256$"):
            parts = stored_hash.split("$")
            if len(parts) != 3:
                return False
            _, salt_hex, expected_hex = parts
            dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 100_000)
            return hmac.compare_digest(dk.hex(), expected_hex)
        return hmac.compare_digest(hashlib.sha256(password.encode("utf-8")).hexdigest(), stored_hash)

    def register_user(self, username: str, password: str, user_groups: Optional[List[str]] = None) -> None:
        """Registers a user account."""
        self._users[username] = UserAccount(
            username=username,
            password_hash=self._hash_password(password),
            user_groups=user_groups or ["Storage Administrator (Provisioning)"],
            is_builtin=username in ["admin", "storage_admin", "view_admin", "security_admin"]
        )

    def update_user(
        self,
        username: str,
        user_groups: Optional[List[str]] = None,
        is_locked: Optional[bool] = None,
        password: Optional[str] = None,
    ) -> UserAccount:
        """Updates a user's roles, lock state, or password."""
        user = self._users.get(username)
        if not user:
            raise PreconditionError(f"User '{username}' not found")
        if user_groups is not None:
            if not user_groups:
                raise PreconditionError("User must belong to at least one role/group")
            user.user_groups = list(user_groups)
        if is_locked is not None:
            if user.username == "admin" and is_locked:
                raise PreconditionError("Cannot lock built-in 'admin' account")
            user.is_locked = bool(is_locked)
            if user.is_locked:
                for tok in [t for t, s in self._sessions.items() if s.username == username]:
                    del self._sessions[tok]
        if password:
            user.password_hash = self._hash_password(password)
        return user

    def delete_user(self, username: str) -> None:
        """Removes a non-builtin user account and invalidates its active sessions."""
        user = self._users.get(username)
        if not user:
            raise PreconditionError(f"User '{username}' not found")
        if user.is_builtin:
            raise PreconditionError(f"Cannot delete built-in administrative account '{username}'")
        del self._users[username]
        for tok in [t for t, s in self._sessions.items() if s.username == username]:
            del self._sessions[tok]

    def list_users(self) -> List[Dict[str, object]]:
        """Returns sanitized user metadata without password hashes."""
        return [
            {
                "user_id": u.username,
                "role": u.user_groups[0] if u.user_groups else "Storage Operator",
                "status": "LOCKED" if u.is_locked else "ACTIVE",
                "permissions": list(u.user_groups),
                "is_builtin": u.is_builtin,
            }
            for u in self._users.values()
        ]

    def authenticate_credentials(self, username: str, password: str) -> UserAccount:
        """Validates username and password."""
        user = self._users.get(username)
        if not user:
            raise AuthenticationError(f"Authentication failed for user '{username}'")
        if not self._verify_password(password, user.password_hash):
            raise AuthenticationError(f"Authentication failed for user '{username}'")
        if user.is_locked:
            raise AuthenticationError(f"User account '{username}' is locked")
        return user

    def get_user(self, username: str) -> Optional[UserAccount]:
        return self._users.get(username)

    def create_rest_session(self, username: str, password: str, current_time: float) -> SessionRecord:
        """Creates an authenticated REST session, enforcing the 64-session limit."""
        # Clean expired sessions first
        self.cleanup_expired_sessions(current_time)

        # Count active REST sessions
        active_rest_sessions = [s for s in self._sessions.values() if s.interface == "REST" and s.is_valid]
        if len(active_rest_sessions) >= self.MAX_REST_SESSIONS:
            raise PreconditionError(
                f"Maximum concurrent REST session limit ({self.MAX_REST_SESSIONS}) reached",
                error_type="MAX_SESSIONS_EXCEEDED"
            )

        user = self.authenticate_credentials(username, password)
        self._session_counter += 1
        session_id = f"sess_{self._session_counter}"
        token = f"vsp_{secrets.token_urlsafe(32)}"

        session = SessionRecord(
            session_id=session_id,
            token=token,
            username=user.username,
            interface="REST",
            created_at=current_time,
            last_accessed_at=current_time
        )
        self._sessions[token] = session
        return session

    def create_cci_session(self, username: str, password: str, current_time: float) -> SessionRecord:
        """Creates an authenticated CCI session (raidcom -login)."""
        user = self.authenticate_credentials(username, password)
        self._session_counter += 1
        session_id = f"cci_sess_{self._session_counter}"
        token = f"cci_{secrets.token_urlsafe(24)}"

        session = SessionRecord(
            session_id=session_id,
            token=token,
            username=user.username,
            interface="CCI",
            created_at=current_time,
            last_accessed_at=current_time
        )
        self._sessions[token] = session
        return session

    def has_any_group(self, username: str, allowed_groups: List[str]) -> bool:
        user = self._users.get(username)
        if not user:
            return False
        user_groups_lower = {g.lower() for g in user.user_groups}
        return any(ag.lower() in user_groups_lower for ag in allowed_groups)

    def require_permission(self, token: str, current_time: float, allowed_groups: Optional[List[str]] = None) -> SessionRecord:
        """Validates session token and enforces group-based RBAC."""
        session = self.validate_token(token, current_time)
        if allowed_groups is not None and not self.has_any_group(session.username, allowed_groups):
            raise AuthorizationError(
                f"User '{session.username}' is not authorized for this operation"
            )
        return session

    def validate_token(self, token: str, current_time: float) -> SessionRecord:
        """Validates an active session token."""
        session = self._sessions.get(token)
        if not session or not session.is_valid:
            raise AuthenticationError("Invalid or expired session token")

        if (current_time - session.last_accessed_at) > session.timeout_seconds:
            session.is_valid = False
            raise AuthenticationError("Session has timed out")

        session.last_accessed_at = current_time
        return session

    def invalidate_session(self, token: str) -> None:
        """Logs out and invalidates a session."""
        if token in self._sessions:
            self._sessions[token].is_valid = False
            del self._sessions[token]

    def cleanup_expired_sessions(self, current_time: float) -> int:
        """Removes expired sessions."""
        expired = [
            token for token, s in self._sessions.items()
            if not s.is_valid or (current_time - s.last_accessed_at) > s.timeout_seconds
        ]
        for token in expired:
            del self._sessions[token]
        return len(expired)

    def get_active_session_count(self, interface: Optional[str] = None) -> int:
        """Returns the number of active valid sessions."""
        if interface:
            return sum(1 for s in self._sessions.values() if s.interface == interface and s.is_valid)
        return sum(1 for s in self._sessions.values() if s.is_valid)
