import json
from unittest.mock import AsyncMock, patch

import pytest

from app.shared.redis import RedisClient


@pytest.fixture
def redis_client():
    return RedisClient(url="redis://localhost:6379", max_connections=10)


@pytest.fixture
def connected_redis(redis_client):
    mock_client = AsyncMock()
    redis_client.client = mock_client
    return redis_client


class TestConnect:
    @pytest.mark.asyncio
    @patch("app.shared.redis.redis.from_url")
    async def test_connect_success(self, mock_from_url, redis_client):
        mock_instance = AsyncMock()
        mock_from_url.return_value = mock_instance

        await redis_client.connect()

        mock_from_url.assert_called_once_with(
            "redis://localhost:6379",
            encoding="utf-8",
            decode_responses=True,
            max_connections=10,
        )
        mock_instance.ping.assert_awaited_once()
        assert redis_client.client is mock_instance

    @pytest.mark.asyncio
    @patch("app.shared.redis.redis.from_url")
    async def test_connect_failure(self, mock_from_url, redis_client):
        import redis as sync_redis

        mock_instance = AsyncMock()
        mock_instance.ping.side_effect = sync_redis.ConnectionError(
            "Connection refused"
        )
        mock_from_url.return_value = mock_instance

        with pytest.raises(sync_redis.ConnectionError):
            await redis_client.connect()


class TestDisconnect:
    @pytest.mark.asyncio
    async def test_disconnect(self, connected_redis):
        await connected_redis.disconnect()

        connected_redis.client is None
        assert connected_redis.client is None

    @pytest.mark.asyncio
    async def test_disconnect_no_client(self, redis_client):
        await redis_client.disconnect()
        assert redis_client.client is None


class TestIsHealthy:
    @pytest.mark.asyncio
    async def test_healthy(self, connected_redis):
        result = await connected_redis.is_healthy()
        assert result is True
        connected_redis.client.ping.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_unhealthy_ping_fails(self, connected_redis):
        connected_redis.client.ping.side_effect = Exception("timeout")
        result = await connected_redis.is_healthy()
        assert result is False

    @pytest.mark.asyncio
    async def test_unhealthy_no_client(self, redis_client):
        result = await redis_client.is_healthy()
        assert result is False


class TestGetCache:
    @pytest.mark.asyncio
    async def test_cache_hit(self, connected_redis):
        cached = {"name": "Test", "value": 42}
        connected_redis.client.get.return_value = json.dumps(cached)

        result = await connected_redis.get_cache("test:key")

        assert result == cached
        connected_redis.client.get.assert_awaited_once_with("test:key")

    @pytest.mark.asyncio
    async def test_cache_miss(self, connected_redis):
        connected_redis.client.get.return_value = None

        result = await connected_redis.get_cache("missing:key")

        assert result is None

    @pytest.mark.asyncio
    async def test_cache_error(self, connected_redis):
        connected_redis.client.get.side_effect = Exception("Redis error")

        result = await connected_redis.get_cache("error:key")

        assert result is None

    @pytest.mark.asyncio
    async def test_no_client(self, redis_client):
        result = await redis_client.get_cache("any:key")
        assert result is None


class TestSetCache:
    @pytest.mark.asyncio
    async def test_set_success(self, connected_redis):
        data = {"name": "Test"}

        result = await connected_redis.set_cache("test:key", data, ttl=600)

        assert result is True
        connected_redis.client.setex.assert_awaited_once_with(
            "test:key", 600, json.dumps(data)
        )

    @pytest.mark.asyncio
    async def test_set_default_ttl(self, connected_redis):
        await connected_redis.set_cache("test:key", "value")

        connected_redis.client.setex.assert_awaited_once_with(
            "test:key", 300, json.dumps("value")
        )

    @pytest.mark.asyncio
    async def test_set_error(self, connected_redis):
        connected_redis.client.setex.side_effect = Exception("Redis error")

        result = await connected_redis.set_cache("test:key", "value")

        assert result is False

    @pytest.mark.asyncio
    async def test_no_client(self, redis_client):
        result = await redis_client.set_cache("test:key", "value")
        assert result is False


class TestDeleteCache:
    @pytest.mark.asyncio
    async def test_delete_success(self, connected_redis):
        result = await connected_redis.delete_cache("test:key")

        assert result is True
        connected_redis.client.delete.assert_awaited_once_with("test:key")

    @pytest.mark.asyncio
    async def test_delete_error(self, connected_redis):
        connected_redis.client.delete.side_effect = Exception("Redis error")

        result = await connected_redis.delete_cache("test:key")

        assert result is False

    @pytest.mark.asyncio
    async def test_no_client(self, redis_client):
        result = await redis_client.delete_cache("test:key")
        assert result is False


class TestBlacklistToken:
    @pytest.mark.asyncio
    async def test_blacklist_success(self, connected_redis):
        result = await connected_redis.blacklist_token("jti-123", ttl=900)

        assert result is True
        connected_redis.client.setex.assert_awaited_once_with(
            "auth:blacklist:jti-123", 900, "1"
        )

    @pytest.mark.asyncio
    async def test_blacklist_error(self, connected_redis):
        connected_redis.client.setex.side_effect = Exception("Redis error")

        result = await connected_redis.blacklist_token("jti-123", ttl=900)

        assert result is False

    @pytest.mark.asyncio
    async def test_no_client(self, redis_client):
        result = await redis_client.blacklist_token("jti-123", ttl=900)
        assert result is False


class TestIsTokenBlacklisted:
    @pytest.mark.asyncio
    async def test_token_is_blacklisted(self, connected_redis):
        connected_redis.client.exists.return_value = 1

        result = await connected_redis.is_token_blacklisted("jti-123")

        assert result is True
        connected_redis.client.exists.assert_awaited_once_with("auth:blacklist:jti-123")

    @pytest.mark.asyncio
    async def test_token_not_blacklisted(self, connected_redis):
        connected_redis.client.exists.return_value = 0

        result = await connected_redis.is_token_blacklisted("jti-123")

        assert result is False

    @pytest.mark.asyncio
    async def test_error(self, connected_redis):
        connected_redis.client.exists.side_effect = Exception("Redis error")

        result = await connected_redis.is_token_blacklisted("jti-123")

        assert result is False

    @pytest.mark.asyncio
    async def test_no_client(self, redis_client):
        result = await redis_client.is_token_blacklisted("jti-123")
        assert result is False


class TestAcquireLock:
    @pytest.mark.asyncio
    async def test_acquire_success(self, connected_redis):
        connected_redis.client.set.return_value = True

        result = await connected_redis.acquire_lock("my-lock", ttl=10)

        assert result is True
        connected_redis.client.set.assert_awaited_once_with(
            "lock:my-lock", "1", nx=True, ex=10
        )

    @pytest.mark.asyncio
    async def test_acquire_already_locked(self, connected_redis):
        connected_redis.client.set.return_value = None

        result = await connected_redis.acquire_lock("my-lock")

        assert result is False

    @pytest.mark.asyncio
    async def test_acquire_error_fail_closed(self, connected_redis):
        connected_redis.client.set.side_effect = Exception("Redis error")

        result = await connected_redis.acquire_lock("my-lock", fail_open=False)

        assert result is False

    @pytest.mark.asyncio
    async def test_acquire_error_fail_open(self, connected_redis):
        connected_redis.client.set.side_effect = Exception("Redis error")

        result = await connected_redis.acquire_lock("my-lock", fail_open=True)

        assert result is True

    @pytest.mark.asyncio
    async def test_no_client_fail_closed(self, redis_client):
        result = await redis_client.acquire_lock("my-lock", fail_open=False)
        assert result is False

    @pytest.mark.asyncio
    async def test_no_client_fail_open(self, redis_client):
        result = await redis_client.acquire_lock("my-lock", fail_open=True)
        assert result is True


class TestReleaseLock:
    @pytest.mark.asyncio
    async def test_release_success(self, connected_redis):
        result = await connected_redis.release_lock("my-lock")

        assert result is True
        connected_redis.client.delete.assert_awaited_once_with("lock:my-lock")

    @pytest.mark.asyncio
    async def test_release_error(self, connected_redis):
        connected_redis.client.delete.side_effect = Exception("Redis error")

        result = await connected_redis.release_lock("my-lock")

        assert result is False

    @pytest.mark.asyncio
    async def test_no_client(self, redis_client):
        result = await redis_client.release_lock("my-lock")
        assert result is False
