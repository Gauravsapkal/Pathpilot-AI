import asyncio
import contextlib
import json
import logging
from typing import Any

import redis
import redis.asyncio as aioredis
from fastapi import WebSocket

from app.core.config import get_settings

logger = logging.getLogger("pathpilot.ws")

WS_REDIS_CHANNEL = "pathpilot:ws:updates"


class RealtimeHub:
    """In-process WebSocket connection manager bridged to Redis Pub/Sub."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._listener_task: asyncio.Task[None] | None = None
        self._stop_event: asyncio.Event | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        self._loop = asyncio.get_running_loop()
        await websocket.accept()
        self._connections.setdefault(user_id, set()).add(websocket)

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self._connections.pop(user_id, None)

    async def dispatch_event(self, payload: dict[str, Any]) -> None:
        """Deliver a JSON notification to a targeted user or all connected clients."""
        target_user_id = payload.get("user_id")
        if target_user_id:
            targets = list(self._connections.get(str(target_user_id), ()))
            target_pairs = [(str(target_user_id), ws) for ws in targets]
        else:
            target_pairs = [
                (uid, ws)
                for uid, sockets in list(self._connections.items())
                for ws in list(sockets)
            ]

        for uid, ws in target_pairs:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(uid, ws)

    def dispatch_from_sync(self, payload: dict[str, Any]) -> None:
        """Schedule local WebSocket delivery when called from synchronous endpoints."""
        if self._loop is None or self._loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.dispatch_event(payload), self._loop)
        except RuntimeError:
            pass

    async def start_redis_listener(self) -> None:
        """Listen to Redis Pub/Sub channel and fan out events to local WebSockets."""
        settings = get_settings()
        if settings.app_env == "test":
            return
        self._loop = asyncio.get_running_loop()
        self._stop_event = asyncio.Event()
        self._listener_task = asyncio.create_task(self._run_listener(settings.redis_url))

    async def stop_redis_listener(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._listener_task is not None:
            self._listener_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._listener_task
            self._listener_task = None

    async def _run_listener(self, redis_url: str) -> None:
        assert self._stop_event is not None
        while not self._stop_event.is_set():
            client: aioredis.Redis | None = None
            pubsub: aioredis.client.PubSub | None = None
            try:
                client = aioredis.from_url(redis_url, decode_responses=True)
                pubsub = client.pubsub()
                await pubsub.subscribe(WS_REDIS_CHANNEL)
                while not self._stop_event.is_set():
                    message = await pubsub.get_message(
                        ignore_subscribe_messages=True, timeout=1.0
                    )
                    if message and isinstance(message.get("data"), str):
                        try:
                            event = json.loads(message["data"])
                            if isinstance(event, dict):
                                await self.dispatch_event(event)
                        except json.JSONDecodeError:
                            continue
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.debug("WebSocket Redis listener reconnecting: %s", exc)
                await asyncio.sleep(2.0)
            finally:
                if pubsub is not None:
                    with contextlib.suppress(Exception):
                        await pubsub.close()
                if client is not None:
                    with contextlib.suppress(Exception):
                        await client.aclose()


realtime_hub = RealtimeHub()


def publish_realtime_event(payload: dict[str, Any]) -> None:
    """Publish a real-time update via Redis Pub/Sub (falling back to local dispatch)."""
    settings = get_settings()
    if settings.app_env != "test":
        try:
            client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
            subscribers = client.publish(WS_REDIS_CHANNEL, json.dumps(payload))
            client.close()
            if isinstance(subscribers, int) and subscribers > 0:
                return
        except Exception as exc:
            logger.debug("Redis Pub/Sub publish unavailable, using local dispatch: %s", exc)

    realtime_hub.dispatch_from_sync(payload)
