from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class UserEntity(BaseModel):
    id: str = Field(alias="_id")
    email: str
    password_hash: str
    first_name: str
    last_name: str
    role: str = "user"
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None

    model_config = {"populate_by_name": True}


class RefreshTokenEntity(BaseModel):
    id: str = Field(alias="_id")
    user_id: str
    jti: str
    family_id: str
    issued_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    replaced_by: Optional[str] = None

    model_config = {"populate_by_name": True}

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    @property
    def is_expired(self) -> bool:
        return datetime.now(self.expires_at.tzinfo) > self.expires_at
