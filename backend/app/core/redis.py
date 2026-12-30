import logging
import time
from typing import Any

import redis

from app.core.config import settings

logger = logging.getLogger("zenex.redis")

_redis_client: redis.Redis | None = None


def get_redis_client() -> redis.Redis:
    """Return a lazily initialized Redis client with short timeouts."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client


def close_redis_client() -> None:
    """Close the shared Redis connection pool cleanly on shutdown."""
    global _redis_client
    if _redis_client is not None:
        _redis_client.close()
        _redis_client = None


def check_redis_health() -> dict[str, Any]:
    """Probe Redis connectivity with PING and measure latency."""
    start = time.perf_counter()
    try:
        client = get_redis_client()
        pong = client.ping()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "status": "ok" if pong else "error",
            "latency_ms": latency_ms,
            "error": None if pong else "Unexpected PING response",
        }
    except Exception as exc:
        logger.warning("Redis health check failed: %s", exc)
        return {"status": "error", "latency_ms": None, "error": str(exc.__class__.__name__)}
