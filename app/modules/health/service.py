from typing import Dict

from app.core.logging import get_logger
from app.shared.database import MongoDB
from app.shared.redis import RedisClient

logger = get_logger(__name__)


class HealthService:
    def __init__(self, db: MongoDB, redis: RedisClient):
        self.db = db
        self.redis = redis

    async def check_liveness(self) -> Dict[str, str]:
        return {"status": "alive"}

    async def check_readiness(self) -> Dict[str, object]:
        mongodb_healthy = await self.db.is_healthy()
        redis_healthy = await self.redis.is_healthy()

        all_healthy = mongodb_healthy and redis_healthy

        return {
            "status": "ready" if all_healthy else "not_ready",
            "checks": {
                "mongodb": "healthy" if mongodb_healthy else "unhealthy",
                "redis": "healthy" if redis_healthy else "unhealthy",
            },
        }
