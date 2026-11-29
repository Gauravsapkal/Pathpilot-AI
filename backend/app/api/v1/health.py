from datetime import UTC, datetime

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from redis import Redis

from app.core.config import get_settings
from app.db.session import check_database_health
from app.schemas.health import (
    DependencyStatus,
    HealthPayload,
    HealthResponse,
    MetaInfo,
    ReadinessPayload,
    ReadinessResponse,
)

router = APIRouter(tags=["health"])


def check_redis_health(redis_url: str) -> tuple[bool, str | None]:
    """Ping Redis with short timeouts to verify cache/broker availability."""
    client: Redis | None = None
    try:
        client = Redis.from_url(redis_url, socket_connect_timeout=1.5, socket_timeout=1.5)
        ok = bool(client.ping())
        return ok, None if ok else "Redis ping returned falsy"
    except Exception as exc:
        return False, str(exc)
    finally:
        if client is not None:
            client.close()


def _get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
def get_health(request: Request) -> HealthResponse:
    """Liveness check confirming the FastAPI service is responsive."""
    settings = get_settings()
    return HealthResponse(
        data=HealthPayload(
            status="ok",
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            timestamp=datetime.now(UTC),
        ),
        meta=MetaInfo(request_id=_get_request_id(request)),
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
def get_readiness(request: Request) -> ReadinessResponse | JSONResponse:
    """Readiness check verifying PostgreSQL and Redis connectivity."""
    settings = get_settings()
    db_ok, db_err = check_database_health()
    redis_ok, redis_err = check_redis_health(settings.redis_url)

    all_ok = db_ok and redis_ok
    payload = ReadinessResponse(
        data=ReadinessPayload(
            status="ok" if all_ok else "degraded",
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            timestamp=datetime.now(UTC),
            dependencies={
                "database": DependencyStatus(
                    status="ok" if db_ok else "unavailable",
                    detail=(
                        None
                        if db_ok
                        else (
                            "PostgreSQL connection failed"
                            if settings.app_env == "production"
                            else db_err
                        )
                    ),
                ),
                "redis": DependencyStatus(
                    status="ok" if redis_ok else "unavailable",
                    detail=(
                        None
                        if redis_ok
                        else (
                            "Redis connection failed"
                            if settings.app_env == "production"
                            else redis_err
                        )
                    ),
                ),
            },
        ),
        meta=MetaInfo(request_id=_get_request_id(request)),
    )

    if not all_ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(mode="json"),
        )
    return payload
