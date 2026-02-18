from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.analytics.service import AnalyticsService


@pytest.fixture
def mock_db():
    db = MagicMock()
    return db


@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    return redis


@pytest.fixture
def service(mock_db, mock_redis):
    return AnalyticsService(db=mock_db, redis=mock_redis)


@pytest.mark.asyncio
async def test_get_category_density_cached(service, mock_redis):
    expected_result = {"key": "value"}
    mock_redis.get_cache.return_value = expected_result

    result = await service.get_category_density()

    assert result == expected_result
    mock_redis.get_cache.assert_called_once_with(service.CACHE_KEY)
    mock_redis.acquire_lock.assert_not_called()


@pytest.mark.asyncio
async def test_get_category_density_calculation(service, mock_db, mock_redis):
    mock_redis.get_cache.side_effect = [
        None,
        None,
    ]  # First check, Second check after lock
    mock_redis.acquire_lock.return_value = True

    mock_collection = MagicMock()
    mock_db.get_collection.return_value = mock_collection

    mock_cursor = AsyncMock()
    mock_cursor.__aiter__.return_value = [
        {"_id": "Electronics", "count": 10},
        {"_id": "Books", "count": 5},
    ]
    mock_collection.aggregate.return_value = mock_cursor

    result = await service.get_category_density()

    assert result["total_items"] == 15
    assert len(result["categories"]) == 2
    assert result["categories"][0]["percentage"] == 66.67
    assert result["categories"][1]["percentage"] == 33.33

    mock_redis.set_cache.assert_called_once()
    mock_redis.release_lock.assert_called_once()


@pytest.mark.asyncio
async def test_invalidate_cache(service, mock_redis):
    await service.invalidate_cache()
    mock_redis.delete_cache.assert_called_once_with(service.CACHE_KEY)
