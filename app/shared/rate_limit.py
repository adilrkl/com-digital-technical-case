from dataclasses import dataclass
from enum import Enum
from typing import Optional

from fastapi import Depends, Request

from app.core.logging import get_logger
from app.shared.dependencies import get_redis
from app.shared.exceptions import RateLimitException
from app.shared.redis import RedisClient

logger = get_logger(__name__)


class RateLimitTier(Enum):
    AUTH_STRICT = "auth_strict"
    ITEMS_WRITE = "items_write"
    ITEMS_READ = "items_read"
    ANALYTICS = "analytics"


@dataclass
class TierConfig:
    limit: int
    window: int  # seconds
    key_prefix: str


TIER_CONFIGS = {
    RateLimitTier.AUTH_STRICT: TierConfig(limit=5, window=60, key_prefix="rl:auth"),
    RateLimitTier.ITEMS_WRITE: TierConfig(
        limit=100, window=60, key_prefix="rl:items:write"
    ),
    RateLimitTier.ITEMS_READ: TierConfig(
        limit=500, window=60, key_prefix="rl:items:read"
    ),
    RateLimitTier.ANALYTICS: TierConfig(limit=30, window=60, key_prefix="rl:analytics"),
}


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimiter:
    FAIL_CLOSED_TIERS = {RateLimitTier.AUTH_STRICT}

    def __init__(self, redis: RedisClient, fail_open: bool = False):
        self.redis = redis
        self.fail_open = fail_open

    async def check(
        self,
        tier: RateLimitTier,
        identifier: str,
        secondary_identifier: Optional[str] = None,
    ) -> None:
        config = TIER_CONFIGS[tier]
        should_fail_closed = tier in self.FAIL_CLOSED_TIERS and not self.fail_open

        primary_key = f"{config.key_prefix}:{identifier}"
        allowed, retry_after = await self._check_key(
            primary_key, config.limit, config.window, should_fail_closed
        )

        if not allowed:
            logger.warning(
                "rate_limit_exceeded", tier=tier.value, identifier=identifier
            )
            raise RateLimitException(retry_after=retry_after)

        if secondary_identifier:
            secondary_key = f"{config.key_prefix}:{secondary_identifier}"
            allowed, retry_after = await self._check_key(
                secondary_key, config.limit, config.window, should_fail_closed
            )
            if not allowed:
                logger.warning(
                    "rate_limit_exceeded",
                    tier=tier.value,
                    identifier=secondary_identifier,
                )
                raise RateLimitException(retry_after=retry_after)

    async def _check_key(
        self, key: str, limit: int, window: int, fail_closed: bool
    ) -> tuple[bool, int]:
        if not self.redis.client:
            if fail_closed:
                logger.error("redis_unavailable_failing_closed_for_security_tier")
                return False, 60
            return True, 0

        try:
            current = await self.redis.client.get(key)
            count = int(current) if current else 0

            if count >= limit:
                ttl = await self.redis.client.ttl(key)
                return False, max(0, ttl)

            pipe = self.redis.client.pipeline()
            pipe.incr(key)
            pipe.expire(key, window)
            await pipe.execute()

            return True, 0
        except Exception as e:
            logger.error("rate_limit_check_error", error=str(e))
            if fail_closed:
                return False, 60
            return True, 0


def get_rate_limiter(
    request: Request,
    redis: RedisClient = Depends(get_redis),
) -> RateLimiter:
    return RateLimiter(redis)


def rate_limit(tier: RateLimitTier):
    async def dependency(
        request: Request,
        limiter: RateLimiter = Depends(get_rate_limiter),
    ) -> None:
        client_ip = get_client_ip(request)
        await limiter.check(tier, client_ip)

    return Depends(dependency)


def rate_limit_auth():
    async def dependency(
        request: Request,
        limiter: RateLimiter = Depends(get_rate_limiter),
    ) -> RateLimiter:
        client_ip = get_client_ip(request)
        await limiter.check(RateLimitTier.AUTH_STRICT, client_ip)
        return limiter

    return Depends(dependency)
