"""WebSocket connection manager and Redis pub/sub bridge for agent events."""

import asyncio
import json
from typing import Set

import redis.asyncio as aioredis
from fastapi import WebSocket

from core.config import settings
from core.logging import get_logger

logger = get_logger(__name__)

AGENT_EVENTS_CHANNEL = "agent-events"


class ConnectionManager:
    """Tracks active WebSocket connections and broadcasts messages to all."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)
        logger.debug("WS client connected; total=%d", len(self._connections))

    def disconnect(self, ws: WebSocket) -> None:
        self._connections.discard(ws)
        logger.debug("WS client disconnected; total=%d", len(self._connections))

    async def broadcast(self, message: str) -> None:
        dead: Set[WebSocket] = set()
        for ws in list(self._connections):
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        self._connections -= dead


manager = ConnectionManager()


async def redis_listener() -> None:
    """Subscribe to Redis 'agent-events' and broadcast every message to WS clients.

    Runs as a background task started in the FastAPI lifespan. Silently exits if
    Redis is unreachable (WebSocket connections still work, just won't receive events).
    """
    try:
        redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        pubsub = redis.pubsub()
        await pubsub.subscribe(AGENT_EVENTS_CHANNEL)
        logger.info("Redis pub/sub listener started on channel '%s'", AGENT_EVENTS_CHANNEL)
        async for message in pubsub.listen():
            if message["type"] == "message":
                await manager.broadcast(message["data"])
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        logger.warning("Redis pub/sub listener stopped: %s", exc)


async def publish_agent_event(event: dict) -> None:
    """Publish an agent event dict to Redis so all WS clients receive it.

    Called by agent nodes after significant state transitions. Fire-and-forget:
    Redis unavailability is logged but does not raise.
    """
    try:
        redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        await redis.publish(AGENT_EVENTS_CHANNEL, json.dumps(event))
        await redis.aclose()
    except Exception as exc:
        logger.warning("Failed to publish agent event to Redis: %s", exc)
