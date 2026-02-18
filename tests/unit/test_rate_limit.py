from unittest.mock import AsyncMock, MagicMock

import pytest

from app.shared.rate_limit import RateLimiter, RateLimitException, RateLimitTier


@pytest.fixture
def mock_redis_client():
    client = MagicMock()
    redis_connection = MagicMock()
    redis_connection.get = AsyncMock()
    redis_connection.set = AsyncMock()
    redis_connection.delete = AsyncMock()
    redis_connection.ttl = AsyncMock()
    redis_connection.exists = AsyncMock()

    pipeline = MagicMock()
    pipeline.execute = AsyncMock()
    redis_connection.pipeline.return_value = pipeline

    client.client = redis_connection
    return client


@pytest.fixture
def rate_limiter(mock_redis_client):
    return RateLimiter(mock_redis_client)


@pytest.mark.asyncio
async def test_check_allowed(rate_limiter, mock_redis_client):
    mock_redis_client.client.get.return_value = "5"  # Current count

    await rate_limiter.check(RateLimitTier.ANALYTICS, "127.0.0.1")

    mock_redis_client.client.pipeline.assert_called()
    pipeline = mock_redis_client.client.pipeline.return_value
    pipeline.incr.assert_called()


@pytest.mark.asyncio
async def test_check_exceeded(rate_limiter, mock_redis_client):
    mock_redis_client.client.get.return_value = "30"  # Limit reached
    mock_redis_client.client.ttl.return_value = 60

    with pytest.raises(RateLimitException):
        await rate_limiter.check(RateLimitTier.ANALYTICS, "127.0.0.1")


@pytest.mark.asyncio
async def test_fail_open_behavior(rate_limiter, mock_redis_client):
    rate_limiter.fail_open = True
    mock_redis_client.client = None  # Redis unavailable

    await rate_limiter.check(RateLimitTier.AUTH_STRICT, "127.0.0.1")


@pytest.mark.asyncio
async def test_fail_closed_behavior(rate_limiter, mock_redis_client):
    rate_limiter.fail_open = False
    mock_redis_client.client = None  # Redis unavailable

    with pytest.raises(RateLimitException):
        await rate_limiter.check(RateLimitTier.AUTH_STRICT, "127.0.0.1")
