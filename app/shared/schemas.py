from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class PaginationMeta(BaseModel):
    current_page: int = Field(..., ge=1, description="Current page number")
    per_page: int = Field(..., ge=1, le=100, description="Items per page")
    total_items: int = Field(..., ge=0, description="Total number of items")
    total_pages: int = Field(..., ge=0, description="Total number of pages")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "current_page": 1,
                "per_page": 20,
                "total_items": 150,
                "total_pages": 8,
            }
        }
    )


class SuccessResponse(BaseModel, Generic[T]):
    """Standard success response wrapper."""

    success: bool = True
    data: T

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": {},
            }
        }
    )


class PaginatedData(BaseModel, Generic[T]):
    items: List[T]
    pagination: PaginationMeta


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response wrapper."""

    success: bool = True
    data: PaginatedData[T]


class ErrorDetail(BaseModel):
    """Error detail model."""

    field: Optional[str] = None
    message: str


class ErrorResponse(BaseModel):
    success: bool = False
    error: str = Field(..., description="Error code")
    message: str = Field(..., description="Human readable error message")
    details: dict = Field(default_factory=dict, description="Additional error details")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": False,
                "error": "VALIDATION_ERROR",
                "message": "Email format is invalid",
                "details": {"field": "email"},
            }
        }
    )


class MessageResponse(BaseModel):
    success: bool = True
    message: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "message": "Operation completed successfully",
            }
        }
    )


class HealthChecks(BaseModel):
    mongodb: str = "unknown"
    redis: str = "unknown"


class HealthStatus(BaseModel):
    status: str
    checks: Optional[HealthChecks] = None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "ready",
                "checks": {
                    "mongodb": "healthy",
                    "redis": "healthy",
                },
            }
        }
    )
