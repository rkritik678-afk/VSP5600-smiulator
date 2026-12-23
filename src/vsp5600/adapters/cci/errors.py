"""Documented CCI Error Codes and Exceptions.

Maps simulator errors to documented HORCM error codes (e.g., EX_CMDRJE, EX_ENAUTH, EX_CMDPER).
Source: MK-90RD7009-76 (CCI Command Reference).
"""

from typing import Optional, Tuple
from vsp5600.core.errors import (
    AuthenticationError,
    AuthorizationError,
    PreconditionError,
    ResourceNotFoundError,
    SimulatorError,
    SyntaxValidationError,
)


class CciErrorCode:
    EX_NORMAL = 0
    EX_CMDRJE = 1   # Command rejected by storage system
    EX_CMDIOE = 2   # Command I/O error
    EX_INVCMD = 3   # Invalid command name
    EX_INVMOD = 4   # Invalid command mode / configuration
    EX_OPTINV = 5   # Invalid option specified
    EX_COMERR = 6   # Communication error / timeout
    EX_ATTHOR = 7   # HORCM not attached / communication failure
    EX_ENAUTH = 8   # Authentication failure
    EX_CMDPER = 9   # Permission denied / unauthorized
    EX_ENORMT = 10  # Remote storage array not reachable


def format_cci_error(exc: Exception, command_name: str = "") -> Tuple[int, str]:
    """Translates Python exceptions into documented CCI return code and error message."""
    if isinstance(exc, AuthenticationError):
        code = CciErrorCode.EX_ENAUTH
        msg = f"HORCM {command_name} error: [EX_ENAUTH] Authentication failed: {exc.message}\n"
    elif isinstance(exc, AuthorizationError):
        code = CciErrorCode.EX_CMDPER
        msg = f"HORCM {command_name} error: [EX_CMDPER] Permission denied: {exc.message}\n"
    elif isinstance(exc, SyntaxValidationError):
        code = CciErrorCode.EX_OPTINV
        msg = f"HORCM {command_name} error: [EX_OPTINV] Invalid option/parameter: {exc.message}\n"
    elif isinstance(exc, ResourceNotFoundError):
        code = CciErrorCode.EX_CMDRJE
        msg = f"HORCM {command_name} error: [EX_CMDRJE] Resource not found: {exc.message}\n"
    elif isinstance(exc, PreconditionError):
        code = CciErrorCode.EX_CMDRJE
        ssb_info = f" (SSB: {exc.ssb1},{exc.ssb2})" if exc.ssb1 and exc.ssb2 else ""
        msg = f"HORCM {command_name} error: [EX_CMDRJE] Command rejected: {exc.message}{ssb_info}\n"
    elif isinstance(exc, SimulatorError):
        code = CciErrorCode.EX_CMDRJE
        ssb_info = f" (SSB: {exc.ssb1},{exc.ssb2})" if exc.ssb1 and exc.ssb2 else ""
        msg = f"HORCM {command_name} error: [EX_CMDRJE] {exc.message}{ssb_info}\n"
    else:
        code = CciErrorCode.EX_CMDIOE
        msg = f"HORCM {command_name} error: [EX_CMDIOE] {str(exc)}\n"

    return code, msg
