from datetime import datetime, timezone

from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.core.database import check_database_health
from app.core.redis import check_redis_health
from app.modules.health.schemas import (
    DependencyStatus,
    HealthResponse,
    LivenessResponse,
    PlatformMetaResponse,
)

router = APIRouter(tags=["System & Health"])


@router.get("/health/live", response_model=LivenessResponse, summary="Liveness probe")
def liveness() -> LivenessResponse:
    return LivenessResponse(
        status="alive",
        service=settings.app_name,
        version=settings.app_version,
    )


@router.get("/health", response_model=HealthResponse, summary="System health overview")
def health_overview() -> HealthResponse:
    db_check = DependencyStatus(**check_database_health())
    redis_check = DependencyStatus(**check_redis_health())
    overall = "ok" if db_check.status == "ok" and redis_check.status == "ok" else "degraded"

    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc).isoformat(),
        checks={"database": db_check, "redis": redis_check},
    )


@router.get("/health/ready", response_model=HealthResponse, summary="Readiness probe")
def readiness(response: Response) -> HealthResponse:
    payload = health_overview()
    if payload.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload


@router.get("/meta", response_model=PlatformMetaResponse, summary="Platform metadata")
def platform_meta() -> PlatformMetaResponse:
    return PlatformMetaResponse(
        name="Zenex 2.0",
        tagline="Learn Together. Grow Together.",
        version=settings.app_version,
        environment=settings.app_env,
        api_prefix=settings.api_v1_prefix,
        architecture="modular-monolith",
        active_phase="Phase 08 — Administration and Production Readiness",
    )
