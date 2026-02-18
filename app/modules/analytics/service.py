import asyncio
from typing import Any, Dict, List

from app.core.logging import get_logger
from app.shared.database import MongoDB
from app.shared.redis import RedisClient

logger = get_logger(__name__)


class AnalyticsService:
    CACHE_KEY = "analytics:category_density"
    CACHE_TTL = 300
    LOCK_NAME = "analytics:category_density:lock"
    LOCK_TTL = 10

    def __init__(self, db: MongoDB, redis: RedisClient):
        self.db = db
        self.redis = redis

    async def get_category_density(self) -> Dict[str, Any]:
        cached = await self.redis.get_cache(self.CACHE_KEY)
        if cached:
            logger.debug("category_density_cache_hit")
            return cached

        acquired = await self.redis.acquire_lock(self.LOCK_NAME, self.LOCK_TTL)

        if acquired:
            try:
                cached = await self.redis.get_cache(self.CACHE_KEY)
                if cached:
                    return cached

                result = await self._calculate_category_density()
                await self.redis.set_cache(self.CACHE_KEY, result, self.CACHE_TTL)

                logger.info("category_density_calculated_and_cached")
                return result
            finally:
                await self.redis.release_lock(self.LOCK_NAME)
        else:
            for _ in range(3):
                await asyncio.sleep(0.5)
                cached = await self.redis.get_cache(self.CACHE_KEY)
                if cached:
                    return cached

            logger.warning("cache_lock_not_acquired_calculating_directly")
            return await self._calculate_category_density()

    async def _calculate_category_density(self) -> Dict[str, Any]:
        collection = self.db.get_collection("items")

        pipeline = [
            {"$match": {"is_deleted": False}},
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]

        cursor = collection.aggregate(pipeline)

        categories: List[Dict[str, Any]] = []
        total_items = 0

        async for doc in cursor:
            categories.append({"category": doc["_id"], "count": doc["count"]})
            total_items += doc["count"]

        for cat in categories:
            cat["percentage"] = (
                round((cat["count"] / total_items) * 100, 2) if total_items > 0 else 0
            )

        return {"total_items": total_items, "categories": categories}

    async def invalidate_cache(self) -> None:
        await self.redis.delete_cache(self.CACHE_KEY)
        logger.info("category_density_cache_invalidated")
