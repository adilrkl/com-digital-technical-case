from typing import List, Optional, Tuple

from app.core.constants import UserRole
from app.core.logging import get_logger
from app.modules.items.models import ItemEntity
from app.modules.items.repository import ItemRepository
from app.modules.items.schemas import ItemResponse
from app.shared.exceptions import AuthorizationException, ItemNotFoundException
from app.shared.redis import RedisClient

logger = get_logger(__name__)

ANALYTICS_CACHE_KEY = "analytics:category_density"


class ItemService:
    """Business logic for item CRUD and analytics cache invalidation."""

    def __init__(self, repo: ItemRepository, redis: RedisClient):
        self.repo = repo
        self.redis = redis

    async def _invalidate_analytics_cache(self) -> None:
        """Drop cached analytics after item data changes."""
        await self.redis.delete_cache(ANALYTICS_CACHE_KEY)
        logger.debug("Analytics cache invalidated due to item change")

    def _to_response(self, item: ItemEntity) -> ItemResponse:
        """Convert entity into API response schema."""
        return ItemResponse(
            id=item.id,
            name=item.name,
            description=item.description,
            category=item.category,
            status=item.status,
            price=item.price,
            quantity=item.quantity,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    async def create_item(
        self,
        owner_id: str,
        name: str,
        category: str,
        status: str,
        description: Optional[str] = None,
        price: Optional[float] = None,
        quantity: Optional[int] = None,
    ) -> ItemResponse:
        """Create an item for the owner and invalidate analytics cache."""
        item = await self.repo.create(
            owner_id=owner_id,
            name=name,
            category=category,
            status=status,
            description=description,
            price=price,
            quantity=quantity,
        )

        await self._invalidate_analytics_cache()
        logger.info(
            "item_created",
            item_id=item.id,
            name=name,
            category=category,
            owner_id=owner_id,
        )

        return self._to_response(item)

    async def get_item(self, item_id: str) -> ItemResponse:
        item = await self.repo.get_by_id(item_id)
        if not item:
            raise ItemNotFoundException()
        return self._to_response(item)

    async def list_items(
        self,
        page: int = 1,
        per_page: int = 20,
        status: Optional[str] = None,
        category: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[List[ItemResponse], int]:
        """Return paginated items and total count."""
        items, total_count = await self.repo.list_items(
            page=page,
            per_page=per_page,
            status=status,
            category=category,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return [self._to_response(item) for item in items], total_count

    async def update_item(
        self,
        item_id: str,
        actor_user_id: str,
        actor_role: str = UserRole.USER,
        name: Optional[str] = None,
        description: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        price: Optional[float] = None,
        quantity: Optional[int] = None,
    ) -> ItemResponse:
        """Update item if caller is owner/admin; invalidate cache when needed."""
        current_item = await self.repo.get_by_id(item_id)
        if not current_item:
            raise ItemNotFoundException()

        if actor_role != UserRole.ADMIN and current_item.owner_id != actor_user_id:
            raise AuthorizationException(
                message="You do not have permission to modify this item"
            )

        item = await self.repo.update(
            item_id=item_id,
            name=name,
            description=description,
            category=category,
            status=status,
            price=price,
            quantity=quantity,
        )

        if not item:
            raise ItemNotFoundException()

        if category is not None:
            await self._invalidate_analytics_cache()

        logger.info(
            "item_updated",
            item_id=item_id,
            changed_fields=list(filter(None, [name, category, status, price])),
        )

        return self._to_response(item)

    async def delete_item(
        self,
        item_id: str,
        actor_user_id: str,
        actor_role: str = UserRole.USER,
    ) -> bool:
        """Soft-delete item if caller is owner/admin and invalidate cache."""
        current_item = await self.repo.get_by_id(item_id)
        if not current_item:
            raise ItemNotFoundException()

        if actor_role != UserRole.ADMIN and current_item.owner_id != actor_user_id:
            raise AuthorizationException(
                message="You do not have permission to delete this item"
            )

        deleted = await self.repo.soft_delete(item_id)

        if not deleted:
            raise ItemNotFoundException()

        await self._invalidate_analytics_cache()
        logger.info("item_deleted", item_id=item_id, soft_delete=True)

        return True
