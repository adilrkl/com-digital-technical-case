from typing import Optional

from app.core.logging import get_logger
from app.modules.auth.models import UserEntity
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import ProfileResponse
from app.shared.exceptions import UserNotFoundException

logger = get_logger(__name__)


class UserService:
    def __init__(self, repo: UserRepository):
        self.repo = repo

    def _to_response(self, user: UserEntity) -> ProfileResponse:
        return ProfileResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
            last_login_at=user.last_login_at,
        )

    async def get_profile(self, user_id: str) -> ProfileResponse:
        user = await self.repo.get_by_id(user_id)

        if not user:
            raise UserNotFoundException()

        return self._to_response(user)

    async def update_profile(
        self,
        user_id: str,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
    ) -> ProfileResponse:
        user = await self.repo.update_profile(
            user_id=user_id,
            first_name=first_name,
            last_name=last_name,
        )

        if not user:
            raise UserNotFoundException()

        logger.info("user_profile_updated", user_id=user_id)

        return self._to_response(user)
