import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from app.modules.items.service import ItemService
from app.modules.items.models import ItemEntity
from app.modules.items.schemas import ItemResponse
from app.shared.exceptions import ItemNotFoundException, AuthorizationException


def make_item_entity(
    item_id: str = "507f1f77bcf86cd799439012",
    owner_id: str = "owner_1",
    name: str = "Test Laptop",
    category: str = "electronics",
    status: str = "active",
    price: float = 999.99,
    quantity: int = 10,
) -> ItemEntity:
    now = datetime.now(timezone.utc)
    return ItemEntity(
        _id=item_id,
        owner_id=owner_id,
        name=name,
        description="A test laptop",
        category=category,
        status=status,
        price=price,
        quantity=quantity,
        is_deleted=False,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def mock_repo():
    return AsyncMock()


@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.delete_cache = AsyncMock(return_value=True)
    return redis


@pytest.fixture
def item_service(mock_repo, mock_redis):
    return ItemService(repo=mock_repo, redis=mock_redis)


class TestCreateItem:
    @pytest.mark.asyncio
    async def test_create_item_success(self, item_service, mock_repo, mock_redis):
        mock_repo.create.return_value = make_item_entity()

        result = await item_service.create_item(
            owner_id="owner_1",
            name="Test Laptop",
            category="electronics",
            status="active",
            description="A test laptop",
            price=999.99,
            quantity=10,
        )

        assert isinstance(result, ItemResponse)
        assert result.name == "Test Laptop"
        assert result.category == "electronics"
        mock_repo.create.assert_called_once()
        mock_redis.delete_cache.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_item_minimal(self, item_service, mock_repo):
        mock_repo.create.return_value = make_item_entity(
            name="Simple Item", category="test", price=None, quantity=None
        )

        result = await item_service.create_item(
            owner_id="owner_1",
            name="Simple Item",
            category="test",
            status="active",
        )

        assert result.name == "Simple Item"


class TestGetItem:
    @pytest.mark.asyncio
    async def test_get_item_success(self, item_service, mock_repo):
        mock_repo.get_by_id.return_value = make_item_entity()

        result = await item_service.get_item("507f1f77bcf86cd799439012")

        assert isinstance(result, ItemResponse)
        assert result.id == "507f1f77bcf86cd799439012"
        mock_repo.get_by_id.assert_called_once_with("507f1f77bcf86cd799439012")

    @pytest.mark.asyncio
    async def test_get_item_not_found(self, item_service, mock_repo):
        mock_repo.get_by_id.return_value = None

        with pytest.raises(ItemNotFoundException):
            await item_service.get_item("nonexistent_id")


class TestListItems:
    @pytest.mark.asyncio
    async def test_list_items_success(self, item_service, mock_repo):
        mock_repo.list_items.return_value = ([make_item_entity()], 1)

        items, total = await item_service.list_items(page=1, per_page=20)

        assert len(items) == 1
        assert total == 1
        assert isinstance(items[0], ItemResponse)

    @pytest.mark.asyncio
    async def test_list_items_with_filters(self, item_service, mock_repo):
        mock_repo.list_items.return_value = ([], 0)

        await item_service.list_items(
            page=1,
            per_page=10,
            status="active",
            category="electronics",
            sort_by="price",
            sort_order="asc",
        )

        mock_repo.list_items.assert_called_once_with(
            page=1,
            per_page=10,
            status="active",
            category="electronics",
            sort_by="price",
            sort_order="asc",
        )

    @pytest.mark.asyncio
    async def test_list_items_empty(self, item_service, mock_repo):
        mock_repo.list_items.return_value = ([], 0)

        items, total = await item_service.list_items()

        assert items == []
        assert total == 0


class TestUpdateItem:
    @pytest.mark.asyncio
    async def test_update_item_success(self, item_service, mock_repo):
        mock_repo.get_by_id.return_value = make_item_entity(owner_id="owner_1")
        mock_repo.update.return_value = make_item_entity(
            name="Updated Laptop", price=1299.99
        )

        result = await item_service.update_item(
            item_id="507f1f77bcf86cd799439012",
            actor_user_id="owner_1",
            name="Updated Laptop",
            price=1299.99,
        )

        assert result.name == "Updated Laptop"
        assert result.price == 1299.99

    @pytest.mark.asyncio
    async def test_update_item_category_invalidates_cache(
        self, item_service, mock_repo, mock_redis
    ):
        mock_repo.get_by_id.return_value = make_item_entity(owner_id="owner_1")
        mock_repo.update.return_value = make_item_entity(category="new_category")

        await item_service.update_item(
            item_id="507f1f77bcf86cd799439012",
            actor_user_id="owner_1",
            category="new_category",
        )

        mock_redis.delete_cache.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_item_not_found(self, item_service, mock_repo):
        mock_repo.get_by_id.return_value = None

        with pytest.raises(ItemNotFoundException):
            await item_service.update_item(
                item_id="nonexistent_id",
                actor_user_id="owner_1",
                name="New Name",
            )

    @pytest.mark.asyncio
    async def test_update_item_forbidden_for_non_owner(self, item_service, mock_repo):
        mock_repo.get_by_id.return_value = make_item_entity(owner_id="owner_1")

        with pytest.raises(AuthorizationException):
            await item_service.update_item(
                item_id="507f1f77bcf86cd799439012",
                actor_user_id="owner_2",
                name="Unauthorized",
            )


class TestDeleteItem:
    @pytest.mark.asyncio
    async def test_delete_item_success(self, item_service, mock_repo, mock_redis):
        mock_repo.get_by_id.return_value = make_item_entity(owner_id="owner_1")
        mock_repo.soft_delete.return_value = True

        result = await item_service.delete_item(
            "507f1f77bcf86cd799439012",
            actor_user_id="owner_1",
        )

        assert result is True
        mock_repo.soft_delete.assert_called_once_with("507f1f77bcf86cd799439012")
        mock_redis.delete_cache.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_item_not_found(self, item_service, mock_repo):
        mock_repo.get_by_id.return_value = None

        with pytest.raises(ItemNotFoundException):
            await item_service.delete_item(
                "nonexistent_id",
                actor_user_id="owner_1",
            )

    @pytest.mark.asyncio
    async def test_delete_item_forbidden_for_non_owner(self, item_service, mock_repo):
        mock_repo.get_by_id.return_value = make_item_entity(owner_id="owner_1")

        with pytest.raises(AuthorizationException):
            await item_service.delete_item(
                "507f1f77bcf86cd799439012",
                actor_user_id="owner_2",
            )
