from typing import List

from pydantic import BaseModel, Field


class CategoryDensityItem(BaseModel):
    category: str = Field(..., description="Category name")
    count: int = Field(..., description="Number of items in category")
    percentage: float = Field(..., description="Percentage of total items")

    class Config:
        json_schema_extra = {
            "example": {
                "category": "electronics",
                "count": 350,
                "percentage": 35.0,
            }
        }


class CategoryDensityData(BaseModel):
    total_items: int = Field(..., description="Total number of items")
    categories: List[CategoryDensityItem] = Field(..., description="Category breakdown")

    class Config:
        json_schema_extra = {
            "example": {
                "total_items": 1000,
                "categories": [
                    {"category": "electronics", "count": 350, "percentage": 35.0},
                    {"category": "clothing", "count": 450, "percentage": 45.0},
                    {"category": "books", "count": 200, "percentage": 20.0},
                ],
            }
        }


class CategoryDensityResponse(BaseModel):
    success: bool = True
    data: CategoryDensityData
