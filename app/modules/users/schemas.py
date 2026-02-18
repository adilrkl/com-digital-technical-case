from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class ProfileResponse(BaseModel):
    id: str = Field(..., description="User ID")
    email: EmailStr = Field(..., description="User email")
    first_name: str = Field(..., description="First name")
    last_name: str = Field(..., description="Last name")
    created_at: datetime = Field(..., description="Account creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "507f1f77bcf86cd799439011",
                "email": "user@example.com",
                "first_name": "Ali",
                "last_name": "Yilmaz",
                "created_at": "2026-02-17T10:00:00Z",
                "updated_at": "2026-02-17T12:00:00Z",
            }
        }


class ProfileUpdateRequest(BaseModel):
    first_name: Optional[str] = Field(
        None, min_length=1, max_length=50, description="First name"
    )
    last_name: Optional[str] = Field(
        None, min_length=1, max_length=50, description="Last name"
    )

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def validate_name(cls, v):
        """Strip whitespace from names."""
        if v is not None:
            return v.strip()
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "first_name": "Ahmet",
                "last_name": "Demir",
            }
        }


class GetProfileResponse(BaseModel):
    success: bool = True
    data: ProfileResponse


class UpdateProfileResponse(BaseModel):
    success: bool = True
    data: ProfileResponse
