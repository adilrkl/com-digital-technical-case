from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppException(Exception):
    def __init__(
        self,
        error_code: str,
        message: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)

    def to_dict(self) -> dict:
        return {
            "success": False,
            "error": self.error_code,
            "message": self.message,
            "details": self.details,
        }


class ValidationException(AppException):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            error_code="VALIDATION_ERROR",
            message=message,
            status_code=400,
            details=details,
        )


class InvalidEmailFormatException(AppException):
    def __init__(self):
        super().__init__(
            error_code="INVALID_EMAIL_FORMAT",
            message="Email format is invalid",
            status_code=400,
        )


class PasswordTooShortException(AppException):
    def __init__(self, min_length: int = 8):
        super().__init__(
            error_code="PASSWORD_TOO_SHORT",
            message=f"Password must be at least {min_length} characters",
            status_code=400,
            details={"min_length": min_length},
        )


class AuthenticationException(AppException):
    def __init__(
        self,
        error_code: str = "UNAUTHORIZED",
        message: str = "Authentication required",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=401,
            details=details,
        )


class InvalidCredentialsException(AuthenticationException):
    def __init__(self):
        super().__init__(
            error_code="INVALID_CREDENTIALS",
            message="Invalid email or password",
        )


class TokenExpiredException(AuthenticationException):
    def __init__(self):
        super().__init__(
            error_code="TOKEN_EXPIRED",
            message="Token has expired",
        )


class TokenInvalidException(AuthenticationException):
    def __init__(self):
        super().__init__(
            error_code="TOKEN_INVALID",
            message="Token is invalid or malformed",
        )


class TokenRevokedException(AuthenticationException):
    def __init__(self):
        super().__init__(
            error_code="TOKEN_REVOKED",
            message="Token has been revoked",
        )


class AuthorizationException(AppException):
    def __init__(self, message: str = "Access forbidden"):
        super().__init__(
            error_code="FORBIDDEN",
            message=message,
            status_code=403,
        )


class AccountDisabledException(AppException):
    def __init__(self):
        super().__init__(
            error_code="ACCOUNT_DISABLED",
            message="Account is disabled. Please contact support.",
            status_code=403,
        )


class NotFoundException(AppException):
    def __init__(
        self,
        error_code: str = "NOT_FOUND",
        message: str = "Resource not found",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=404,
            details=details,
        )


class UserNotFoundException(NotFoundException):
    def __init__(self):
        super().__init__(
            error_code="USER_NOT_FOUND",
            message="User not found",
        )


class ItemNotFoundException(NotFoundException):
    def __init__(self, item_id: Optional[str] = None):
        details = {"item_id": item_id} if item_id else {}
        super().__init__(
            error_code="ITEM_NOT_FOUND",
            message="Item not found",
            details=details,
        )


class ConflictException(AppException):
    def __init__(
        self,
        error_code: str = "CONFLICT",
        message: str = "Resource conflict",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=409,
            details=details,
        )


class DuplicateEmailException(ConflictException):
    def __init__(self):
        super().__init__(
            error_code="DUPLICATE_EMAIL",
            message="Email is already registered",
        )


class RateLimitException(AppException):
    def __init__(self, retry_after: int = 60):
        super().__init__(
            error_code="RATE_LIMIT_EXCEEDED",
            message="Too many requests. Please try again later.",
            status_code=429,
            details={"retry_after": retry_after},
        )
        self.retry_after = retry_after


class InternalServerException(AppException):
    def __init__(self, message: str = "Internal server error"):
        super().__init__(
            error_code="INTERNAL_ERROR",
            message=message,
            status_code=500,
        )


class ServiceUnavailableException(AppException):
    def __init__(self, service: str = "service"):
        super().__init__(
            error_code="SERVICE_UNAVAILABLE",
            message=f"{service} is currently unavailable",
            status_code=503,
            details={"service": service},
        )


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    response = JSONResponse(status_code=exc.status_code, content=exc.to_dict())
    if isinstance(exc, RateLimitException):
        response.headers["Retry-After"] = str(exc.retry_after)
    return response


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": "HTTP_ERROR",
            "message": exc.detail,
            "details": {},
        },
    )


async def request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": "VALIDATION_ERROR",
            "message": "Request validation failed",
            "details": {"validation_errors": exc.errors()},
        },
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "INTERNAL_ERROR",
            "message": "An unexpected error occurred",
            "details": {},
        },
    )
