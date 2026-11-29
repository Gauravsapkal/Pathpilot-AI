import threading
import time
from collections import defaultdict
from typing import cast

from fastapi import HTTPException, Request, status
from redis import Redis

from app.core.config import get_settings


class InMemoryRateLimiter:
    """Thread-safe local fallback rate limiter for test or offline environments."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            timestamps = [ts for ts in self._buckets[key] if ts > cutoff]
            if len(timestamps) >= limit:
                retry_after = max(1, int(window_seconds - (now - timestamps[0])))
                self._buckets[key] = timestamps
                return False, retry_after
            timestamps.append(now)
            self._buckets[key] = timestamps
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


_memory_limiter = InMemoryRateLimiter()


def reset_in_memory_rate_limiter() -> None:
    """Clear in-memory rate limit buckets (used by automated test fixtures)."""
    _memory_limiter.reset()


def enforce_rate_limit(
    request: Request,
    scope: str,
    limit: int = 10,
    window_seconds: int = 60,
    identifier: str | None = None,
) -> None:
    """Enforce Redis-backed rate limit per scope + IP/identifier."""
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return

    client_ip = request.client.host if request.client else "unknown"
    key = f"rl:{scope}:{identifier or client_ip}"

    if settings.app_env != "test":
        client: Redis | None = None
        try:
            client = Redis.from_url(
                settings.redis_url, socket_connect_timeout=0.5, socket_timeout=0.5
            )
            current = cast(int, client.incr(key))
            if current == 1:
                client.expire(key, window_seconds)
            if current > limit:
                ttl = cast(int, client.ttl(key)) or window_seconds
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait before trying again.",
                    headers={"Retry-After": str(max(1, ttl))},
                )
            return
        except HTTPException:
            raise
        except Exception:
            # Graceful fallback to process-local limiter when Redis is temporarily unreachable
            pass
        finally:
            if client is not None:
                client.close()

    allowed, retry_after = _memory_limiter.check(key, limit, window_seconds)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )


def rate_limit_dependency(scope: str, limit: int = 10, window_seconds: int = 60):
    """FastAPI route dependency factory for rate-limited endpoints."""

    def _dependency(request: Request) -> None:
        enforce_rate_limit(request, scope=scope, limit=limit, window_seconds=window_seconds)

    return _dependency
