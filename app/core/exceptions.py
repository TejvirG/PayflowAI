"""
Custom application exceptions and FastAPI exception handlers.
"""
from fastapi import Request, status
from fastapi.responses import JSONResponse


class AppException(Exception):
    """Base class for application-level exceptions."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class CredentialsException(AppException):
    def __init__(self, message: str = "Could not validate credentials"):
        super().__init__(message, status.HTTP_401_UNAUTHORIZED)


class InvalidApiKeyException(AppException):
    def __init__(self, message: str = "Invalid or inactive API key"):
        super().__init__(message, status.HTTP_401_UNAUTHORIZED)


class PermissionDeniedException(AppException):
    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(message, status.HTTP_403_FORBIDDEN)


class NotFoundException(AppException):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, status.HTTP_404_NOT_FOUND)


class FraudDetectedException(AppException):
    def __init__(self, message: str = "Payment rejected due to suspected fraud", fraud_score: float = 0):
        self.fraud_score = fraud_score
        super().__init__(message, status.HTTP_403_FORBIDDEN)


class DuplicateResourceException(AppException):
    def __init__(self, message: str = "Resource already exists"):
        super().__init__(message, status.HTTP_409_CONFLICT)


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    payload = {"error": exc.__class__.__name__, "message": exc.message}
    if isinstance(exc, FraudDetectedException):
        payload["fraud_score"] = exc.fraud_score
    return JSONResponse(status_code=exc.status_code, content=payload)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "InternalServerError", "message": "An unexpected error occurred"},
    )
