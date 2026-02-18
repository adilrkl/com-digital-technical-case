from fastapi import APIRouter, Depends

from app.modules.analytics.schemas import CategoryDensityResponse
from app.modules.analytics.service import AnalyticsService
from app.shared.dependencies import get_analytics_service
from app.shared.rate_limit import RateLimitTier, rate_limit

router = APIRouter(prefix="/api/items/analytics", tags=["Analytics"])


@router.get(
    "/category-density",
    response_model=CategoryDensityResponse,
    summary="Get category density",
    dependencies=[rate_limit(RateLimitTier.ANALYTICS)],
)
async def get_category_density(
    analytics_service: AnalyticsService = Depends(get_analytics_service),
):
    data = await analytics_service.get_category_density()
    return CategoryDensityResponse(success=True, data=data)
