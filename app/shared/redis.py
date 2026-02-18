import json
from typing import Any, Optional

import redis.asyncio as redis
from redis.asyncio import Redis

from app.core.logging import get_logger

logger = get_logger(__name__)


class RedisClient:
    def __init__(self, url: str, max_connections: int = 50):
        self.url = url
        self.max_connections = max_connections
        self.client: Optional[Redis] = None

    async def connect(self) -> None:
        try:
            self.client = redis.from_url(
                self.url,
                encoding="utf-8",
                decode_responses=True,
                max_connections=self.max_connections,
            )
            await self.client.ping()
            logger.info("connected_to_redis")
        except redis.ConnectionError as e:
            logger.error("failed_to_connect_to_redis", error=str(e))
            raise

    async def disconnect(self) -> None:
        if self.client:
            await self.client.close()
            self.client = None
            logger.info("Disconnected from Redis")

    async def is_healthy(self) -> bool:
        if not self.client:
            return False
        try:
            await self.client.ping()
            return True
        except Exception:
            return False

    async def get_cache(self, key: str) -> Optional[Any]:
        if not self.client:
            return None
        try:
            value = await self.client.get(key)
            return json.loads(value) if value else None
        except Exception as e:
            logger.warning("redis_get_cache_error", error=str(e), key=key)
            return None

    async def set_cache(self, key: str, value: Any, ttl: int = 300) -> bool:
        if not self.client:
            return False
        try:
            await self.client.setex(key, ttl, json.dumps(value))
            return True
        except Exception as e:
            logger.warning("redis_set_cache_error", error=str(e), key=key)
            return False

    async def delete_cache(self, key: str) -> bool:
        if not self.client:
            return False
        try:
            await self.client.delete(key)
            return True
        except Exception as e:
            logger.warning("redis_delete_cache_error", error=str(e), key=key)
            return False

    async def blacklist_token(self, jti: str, ttl: int) -> bool:
        if not self.client:
            return False
        try:
            await self.client.setex(f"auth:blacklist:{jti}", ttl, "1")
            return True
        except Exception as e:
            logger.warning(f"Redis blacklist_token error: {e}")
            return False

    async def is_token_blacklisted(self, jti: str) -> bool:
        if not self.client:
            return False
        try:
            return await self.client.exists(f"auth:blacklist:{jti}") > 0
        except Exception as e:
            logger.warning(f"Redis is_token_blacklisted error: {e}")
            return False

    async def acquire_lock(
        self, name: str, ttl: int = 10, fail_open: bool = False
    ) -> bool:
        if not self.client:
            logger.error(f"Redis unavailable, cannot acquire lock: {name}")
            return fail_open
        try:
            result = await self.client.set(f"lock:{name}", "1", nx=True, ex=ttl)
            return result is not None
        except Exception as e:
            logger.error(f"Redis acquire_lock error: {e}")
            return fail_open

    async def release_lock(self, name: str) -> bool:
        if not self.client:
            return False
        try:
            await self.client.delete(f"lock:{name}")
            return True
        except Exception as e:
            logger.error(f"Redis release_lock error: {e}")
            return False
