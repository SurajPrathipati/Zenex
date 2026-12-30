import asyncio
import json
import logging
import time
from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import WebSocket

from app.core.config import settings
from app.core.redis import get_redis_client

logger = logging.getLogger("zenex.ws")

WS_CHANNEL = "zenex:ws:events"
_redis_retry_after: float = 0.0
_REDIS_BACKOFF_SECONDS: float = 30.0


class MessagingHub:
    """Tracks live WebSocket connections, presence, and fan-out (Redis-aware)."""

    def __init__(self) -> None:
        self._connections: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: UUID, websocket: WebSocket) -> bool:
        """Register socket. Returns True if user transitioned offline -> online."""
        async with self._lock:
            was_offline = len(self._connections[user_id]) == 0
            self._connections[user_id].add(websocket)
            return was_offline

    async def disconnect(self, user_id: UUID, websocket: WebSocket) -> bool:
        """Unregister socket. Returns True if user transitioned online -> offline."""
        async with self._lock:
            sockets = self._connections.get(user_id)
            if not sockets:
                return False
            sockets.discard(websocket)
            if not sockets:
                self._connections.pop(user_id, None)
                return True
            return False

    def is_online(self, user_id: UUID) -> bool:
        return bool(self._connections.get(user_id))

    def online_map(self, user_ids: list[UUID]) -> dict[str, bool]:
        return {str(uid): self.is_online(uid) for uid in user_ids}

    async def send_to_user(self, user_id: UUID, payload: dict[str, Any]) -> None:
        sockets = list(self._connections.get(user_id, ()))
        if not sockets:
            return
        text = json.dumps(payload, default=str)
        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections.get(user_id, set()).discard(ws)

    async def broadcast_to_users(self, user_ids: list[UUID], payload: dict[str, Any]) -> None:
        global _redis_retry_after
        for uid in set(user_ids):
            await self.send_to_user(uid, payload)
        # Also publish to Redis pub/sub for multi-worker setups (best-effort with backoff)
        if settings.app_env == "test":
            return
        now = time.monotonic()
        if now < _redis_retry_after:
            return
        try:
            client = get_redis_client()
            client.publish(
                WS_CHANNEL,
                json.dumps({"recipients": [str(u) for u in set(user_ids)], "payload": payload}, default=str),
            )
        except Exception:
            _redis_retry_after = now + _REDIS_BACKOFF_SECONDS


hub = MessagingHub()
