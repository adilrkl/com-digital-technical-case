from fastapi import APIRouter, Depends, Response, status

from app.modules.health.service import HealthService
from app.shared.dependencies import get_health_service
from app.shared.schemas import HealthChecks, HealthStatus

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "/live",
    response_model=HealthStatus,
    summary="Liveness check",
    description="Check if the application is alive.",
)
async def liveness(
    health_service: HealthService = Depends(get_health_service),
):
    result = await health_service.check_liveness()
    return HealthStatus(status=result["status"])


@router.get(
    "/ready",
    response_model=HealthStatus,
    summary="Readiness check",
    description="Check if the application is ready to serve traffic.",
)
async def readiness(
    response: Response,
    health_service: HealthService = Depends(get_health_service),
):
    result = await health_service.check_readiness()

    if result["status"] != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthStatus(
        status=result["status"],
        checks=HealthChecks(**result["checks"]),
    )
