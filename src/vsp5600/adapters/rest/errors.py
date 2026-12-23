"""Documented REST API Error Handling.

Formats HTTP error responses with documented error structure, detail codes,
and SSB1/SSB2 error codes matching MK-26VSP1B027-04.
"""

from typing import Any, Dict
from fastapi import HTTPException
from vsp5600.core.errors import (
    AuthenticationError,
    AuthorizationError,
    PreconditionError,
    ResourceNotFoundError,
    SimulatorError,
    SyntaxValidationError,
)


def create_http_error(exc: Exception) -> HTTPException:
    """Converts simulator exceptions into standard FastAPI HTTPException."""
    if isinstance(exc, AuthenticationError):
        return HTTPException(
            status_code=401,
            detail={
                "errorSource": "ConfigurationManager",
                "message": exc.message,
                "errorCode": "UNAUTHORIZED",
                "detailCode": "401001"
            }
        )
    elif isinstance(exc, AuthorizationError):
        return HTTPException(
            status_code=403,
            detail={
                "errorSource": "ConfigurationManager",
                "message": exc.message,
                "errorCode": "FORBIDDEN",
                "detailCode": "403001"
            }
        )
    elif isinstance(exc, ResourceNotFoundError):
        return HTTPException(
            status_code=404,
            detail={
                "errorSource": "ConfigurationManager",
                "message": exc.message,
                "errorCode": "RESOURCE_NOT_FOUND",
                "detailCode": "404001"
            }
        )
    elif isinstance(exc, SyntaxValidationError):
        return HTTPException(
            status_code=400,
            detail={
                "errorSource": "ConfigurationManager",
                "message": exc.message,
                "errorCode": "INVALID_PARAMETER",
                "detailCode": "400001"
            }
        )
    elif isinstance(exc, PreconditionError):
        return HTTPException(
            status_code=exc.http_status,
            detail={
                "errorSource": "ConfigurationManager",
                "message": exc.message,
                "errorCode": exc.rest_error_code or "PRECONDITION_FAILED",
                "ssb1": exc.ssb1,
                "ssb2": exc.ssb2,
                "detailCode": "400002"
            }
        )
    elif isinstance(exc, SimulatorError):
        return HTTPException(
            status_code=exc.http_status,
            detail={
                "errorSource": "ConfigurationManager",
                "message": exc.message,
                "errorCode": exc.rest_error_code or exc.error_type,
                "ssb1": exc.ssb1,
                "ssb2": exc.ssb2
            }
        )
    else:
        return HTTPException(
            status_code=500,
            detail={
                "errorSource": "ConfigurationManager",
                "message": str(exc),
                "errorCode": "INTERNAL_SERVER_ERROR"
            }
        )
