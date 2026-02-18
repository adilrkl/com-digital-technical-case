from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ItemEntity(BaseModel):
    id: str = Field(alias="_id")
    owner_id: str
    name: str
    description: Optional[str] = None
    category: str
    status: str
    price: Optional[float] = None
    quantity: Optional[int] = None
    is_deleted: bool = False
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None

    model_config = {"populate_by_name": True}
