from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.shared.schemas import PaginationMeta


class ItemStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    OUT_OF_STOCK = "out_of_stock"


class SortBy(str, Enum):
    CREATED_AT = "created_at"
    NAME = "name"
    PRICE = "price"


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class CreateItemRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Item name")
    description: Optional[str] = Field(
        None, max_length=1000, description="Item description"
    )
    category: str = Field(
        ..., min_length=1, max_length=100, description="Item category"
    )
    status: ItemStatus = Field(default=ItemStatus.ACTIVE, description="Item status")
    price: Optional[float] = Field(None, ge=0, description="Item price")
    quantity: Optional[int] = Field(None, ge=0, description="Item quantity")

    @field_validator("name", "category")
    @classmethod
    def strip_whitespace(cls, v: str) -> str:
        return v.strip()

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Laptop",
                "description": "15 inch gaming laptop",
                "category": "electronics",
                "status": "active",
                "price": 15000.00,
                "quantity": 50,
            }
        }


class UpdateItemRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    category: Optional[str] = Field(None, min_length=1, max_length=100)
    status: Optional[ItemStatus] = None
    price: Optional[float] = Field(None, ge=0)
    quantity: Optional[int] = Field(None, ge=0)

    @field_validator("name", "category", mode="before")
    @classmethod
    def strip_whitespace(cls, v):
        if v is not None and isinstance(v, str):
            return v.strip()
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Gaming Laptop Pro",
                "price": 17500.00,
                "quantity": 45,
            }
        }


class ListItemsQuery(BaseModel):
    page: int = Field(default=1, ge=1, description="Page number")
    per_page: int = Field(default=20, ge=1, le=100, description="Items per page")
    status: Optional[ItemStatus] = Field(None, description="Filter by status")
    category: Optional[str] = Field(None, description="Filter by category")
    sort_by: SortBy = Field(default=SortBy.CREATED_AT, description="Sort field")
    sort_order: SortOrder = Field(default=SortOrder.DESC, description="Sort order")


class ItemResponse(BaseModel):
    id: str = Field(..., description="Item ID")
    name: str = Field(..., description="Item name")
    description: Optional[str] = Field(None, description="Item description")
    category: str = Field(..., description="Item category")
    status: str = Field(..., description="Item status")
    price: Optional[float] = Field(None, description="Item price")
    quantity: Optional[int] = Field(None, description="Item quantity")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "507f1f77bcf86cd799439012",
                "name": "Laptop",
                "description": "15 inch gaming laptop",
                "category": "electronics",
                "status": "active",
                "price": 15000.00,
                "quantity": 50,
                "created_at": "2026-02-17T10:00:00Z",
                "updated_at": "2026-02-17T10:00:00Z",
            }
        }


class ListItemsResponse(BaseModel):
    success: bool = True
    data: List[ItemResponse]
    meta: "PaginationMeta"


class GetItemResponse(BaseModel):
    success: bool = True
    data: ItemResponse


class CreateItemResponse(BaseModel):
    success: bool = True
    data: ItemResponse


class UpdateItemResponse(BaseModel):
    success: bool = True
    data: ItemResponse


class DeleteItemResponse(BaseModel):
    success: bool = True
    message: str = "Item deleted successfully"

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Item deleted successfully",
            }
        }
