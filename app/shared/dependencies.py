from typing import TYPE_CHECKING, Optional

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.shared.database import MongoDB
from app.shared.redis import RedisClient
from app.shared.security import SecurityService

if TYPE_CHECKING:
    from app.modules.analytics.service import AnalyticsService
    from app.modules.auth.repository import AuthRepository
    from app.modules.auth.service import AuthService
    from app.modules.health.service import HealthService
    from app.modules.items.repository import ItemRepository
    from app.modules.items.service import ItemService
    from app.modules.users.repository import UserRepository
    from app.modules.users.service import UserService

_mongodb: Optional[MongoDB] = None
_redis: Optional[RedisClient] = None
_security: Optional[SecurityService] = None


async def init_dependencies(settings: Settings) -> None:
    global _mongodb, _redis, _security

    _mongodb = MongoDB(
        uri=settings.MONGO_URI,
        db_name=settings.MONGO_DB_NAME,
        min_pool_size=settings.MONGO_MIN_POOL_SIZE,
        max_pool_size=settings.MONGO_MAX_POOL_SIZE,
    )
    _redis = RedisClient(
        url=settings.REDIS_URL,
        max_connections=settings.REDIS_MAX_CONNECTIONS,
    )

    await _mongodb.connect()
    await _redis.connect()

    _security = SecurityService(settings=settings, redis=_redis)


async def shutdown_dependencies() -> None:
    global _mongodb, _redis, _security

    if _mongodb:
        await _mongodb.disconnect()
    if _redis:
        await _redis.disconnect()

    _mongodb = None
    _redis = None
    _security = None


def get_mongodb() -> MongoDB:
    if _mongodb is None:
        raise RuntimeError("MongoDB not initialized. Call init_dependencies first.")
    return _mongodb


def get_redis() -> RedisClient:
    if _redis is None:
        raise RuntimeError("Redis not initialized. Call init_dependencies first.")
    return _redis


def get_security_service() -> SecurityService:
    if _security is None:
        raise RuntimeError(
            "SecurityService not initialized. Call init_dependencies first."
        )
    return _security


def get_auth_repository(db: MongoDB = Depends(get_mongodb)) -> "AuthRepository":
    from app.modules.auth.repository import AuthRepository

    return AuthRepository(db)


def get_user_repository(db: MongoDB = Depends(get_mongodb)) -> "UserRepository":
    from app.modules.users.repository import UserRepository

    return UserRepository(db)


def get_item_repository(db: MongoDB = Depends(get_mongodb)) -> "ItemRepository":
    from app.modules.items.repository import ItemRepository

    return ItemRepository(db)


def get_auth_service(
    repo: "AuthRepository" = Depends(get_auth_repository),
    redis: RedisClient = Depends(get_redis),
    security: SecurityService = Depends(get_security_service),
    settings: Settings = Depends(get_settings),
) -> "AuthService":
    from app.modules.auth.service import AuthService

    return AuthService(repo, redis, security, settings)


def get_user_service(
    repo: "UserRepository" = Depends(get_user_repository),
) -> "UserService":
    from app.modules.users.service import UserService

    return UserService(repo)


def get_item_service(
    repo: "ItemRepository" = Depends(get_item_repository),
    redis: RedisClient = Depends(get_redis),
) -> "ItemService":
    from app.modules.items.service import ItemService

    return ItemService(repo, redis)


def get_analytics_service(
    db: MongoDB = Depends(get_mongodb),
    redis: RedisClient = Depends(get_redis),
) -> "AnalyticsService":
    from app.modules.analytics.service import AnalyticsService

    return AnalyticsService(db, redis)


def get_health_service(
    db: MongoDB = Depends(get_mongodb),
    redis: RedisClient = Depends(get_redis),
) -> "HealthService":
    from app.modules.health.service import HealthService

    return HealthService(db, redis)
