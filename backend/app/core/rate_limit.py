import logging
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import settings
from app.core.errors import AppError
from app.core.redis import get_redis_client

logger = logging.getLogger("zenex.rate_limit")

_memory_buckets: dict[str, deque[float]] = defaultdict(deque)
_memory_lock = threading.Lock()
_redis_retry_after: float = 0.0
_REDIS_BACKOFF_SECONDS: float = 30.0


def reset_memory_rate_limits() -> None:
    """Helper used in tests to clear fallback in-memory rate limit buckets."""
    global _redis_retry_after
    _redis_retry_after = 0.0
    with _memory_lock:
        _memory_buckets.clear()


def _check_memory(key: str, limit: int, window_seconds: int) -> bool:
    now = time.monotonic()
    cutoff = now - window_seconds
    with _memory_lock:
        bucket = _memory_buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


def _check_redis(key: str, limit: int, window_seconds: int) -> bool | None:
    global _redis_retry_after
    now = time.monotonic()
    if now < _redis_retry_after:
        return None
    try:
        client = get_redis_client()
        redis_key = f"zenex:rl:{key}"
        current = client.incr(redis_key)
        if current == 1:
            client.expire(redis_key, window_seconds)
        return current <= limit
    except Exception:
        _redis_retry_after = now + _REDIS_BACKOFF_SECONDS
        return None


def rate_limit(scope: str, *, limit: int, window_seconds: int):
    """FastAPI dependency enforcing rate limits via Redis (with in-memory fallback)."""

    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        client_ip = request.client.host if request.client else "unknown"
        bucket_key = f"{scope}:{client_ip}"

        allowed = _check_redis(bucket_key, limit, window_seconds)
        if allowed is None:
            allowed = _check_memory(bucket_key, limit, window_seconds)

        if not allowed:
            logger.warning("Rate limit exceeded for scope=%s ip=%s", scope, client_ip)
            raise AppError(
                "Too many requests. Please wait before trying again.",
                status_code=429,
                code="rate_limit_exceeded",
            )

    return dependency
