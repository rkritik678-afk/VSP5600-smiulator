"""Structured Error Model for VSP 5600 Behavioral Simulator.

Maintains dual-mapping between documented CCI Sense / SSB1 / SSB2 codes
and Configuration Manager REST API HTTP / RFC 7807 error structures.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class SimulatorError(Exception):
    """Authoritative base error class for the VSP 5600 simulator."""
    message: str
    error_type: str = "GENERIC_ERROR"
    http_status: int = 400
    ssb1: Optional[str] = None
    ssb2: Optional[str] = None
    rest_message_id: Optional[str] = None
    rest_error_code: Optional[str] = None
    source_reference: Optional[str] = None

    def __str__(self) -> str:
        ssb_str = f" [SSB: {self.ssb1}/{self.ssb2}]" if self.ssb1 and self.ssb2 else ""
        return f"{self.error_type}: {self.message}{ssb_str}"


class SyntaxValidationError(SimulatorError):
    """Raised when command syntax or parameter validation fails."""
    def __init__(self, message: str, source_reference: Optional[str] = None):
        super().__init__(
            message=message,
            error_type="SYNTAX_ERROR",
            http_status=400,
            rest_error_code="INVALID_PARAMETER",
            source_reference=source_reference
        )


class ResourceNotFoundError(SimulatorError):
    """Raised when an LDEV, Pool, or Port is not found in the state tree."""
    def __init__(self, resource_name: str, resource_id: str, source_reference: Optional[str] = None):
        super().__init__(
            message=f"{resource_name} '{resource_id}' not found in storage array",
            error_type="RESOURCE_NOT_FOUND",
            http_status=404,
            rest_error_code="NOT_FOUND",
            source_reference=source_reference
        )


class PreconditionError(SimulatorError):
    """Raised when operation preconditions are not satisfied."""
    def __init__(
        self,
        message: str,
        ssb1: Optional[str] = None,
        ssb2: Optional[str] = None,
        source_reference: Optional[str] = None,
        error_type: str = "PRECONDITION_FAILED",
        **kwargs
    ):
        super().__init__(
            message=message,
            error_type=error_type,
            http_status=409,
            ssb1=ssb1,
            ssb2=ssb2,
            rest_error_code="INVALID_STATE",
            source_reference=source_reference
        )


class LicenseRequirementError(SimulatorError):
    """Raised when required product license is missing or capacity exceeded."""
    def __init__(self, product_name: str, source_reference: Optional[str] = None):
        super().__init__(
            message=f"Required license for '{product_name}' is not installed or enabled",
            error_type="LICENSE_REQUIRED",
            http_status=403,
            ssb1="2E31",
            ssb2="2301",
            rest_error_code="LICENSE_NOT_INSTALLED",
            source_reference=source_reference
        )


class FirmwarePrerequisiteError(SimulatorError):
    """Raised when a feature-specific firmware prerequisite is not met."""
    def __init__(
        self,
        feature_name: str,
        required_firmware: str,
        source_reference: Optional[str] = None
    ):
        super().__init__(
            message=f"Feature '{feature_name}' requires firmware baseline '{required_firmware}'",
            error_type="FIRMWARE_PREREQUISITE_NOT_MET",
            http_status=409,
            rest_error_code="UNSUPPORTED_MICROCODE_VERSION",
            source_reference=source_reference
        )


class LockConflictError(SimulatorError):
    """Raised when a resource lock cannot be acquired."""
    def __init__(self, resource_id: str):
        super().__init__(
            message=f"Resource '{resource_id}' is locked by another operation",
            error_type="RESOURCE_LOCKED",
            http_status=409,
            rest_error_code="RESOURCE_LOCKED"
        )


class AuthenticationError(SimulatorError):
    """Raised when user credentials or session tokens fail authentication."""
    def __init__(self, message: str = "Authentication failed", source_reference: Optional[str] = None):
        super().__init__(
            message=message,
            error_type="AUTHENTICATION_FAILED",
            http_status=401,
            rest_error_code="UNAUTHORIZED",
            source_reference=source_reference
        )


class AuthorizationError(SimulatorError):
    """Raised when an authenticated user lacks permission for a resource/operation."""
    def __init__(self, message: str = "Permission denied", source_reference: Optional[str] = None):
        super().__init__(
            message=message,
            error_type="AUTHORIZATION_FAILED",
            http_status=403,
            rest_error_code="FORBIDDEN",
            source_reference=source_reference
        )

