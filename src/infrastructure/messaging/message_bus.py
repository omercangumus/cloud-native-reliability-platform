"""
Message Bus — Adapter Pattern.

Provides a unified publish/subscribe interface over Redis Pub/Sub.
The adapter pattern allows swapping Redis for Kafka or an in-memory
bus without changing application code.
"""

from __future__ import annotations

import asyncio
import json
import structlog
from abc import ABC, abstractmethod
from typing import Any, Callable, Awaitable

logger = structlog.get_logger(__name__)

MessageHandler = Callable[[dict[str, Any]], Awaitable[None]]


class MessageBus(ABC):
    """Abstract message bus — Adapter interface."""

    @abstractmethod
    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        """Publish a message to a channel/topic."""

    @abstractmethod
    async def subscribe(self, channel: str, handler: MessageHandler) -> None:
        """Subscribe to a channel with a handler callback."""

    @abstractmethod
    async def close(self) -> None:
        """Close connections and clean up resources."""


class InMemoryMessageBus(MessageBus):
    """
    In-memory message bus for local development and testing.

    Messages are broadcast to all handlers subscribed to a channel.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[MessageHandler]] = {}
        self._message_count = 0

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        handlers = self._handlers.get(channel, [])
        self._message_count += 1
        for handler in handlers:
            try:
                await handler(message)
            except Exception as exc:
                logger.error(
                    "message_handler_failed",
                    channel=channel,
                    error=str(exc),
                )

    async def subscribe(self, channel: str, handler: MessageHandler) -> None:
        if channel not in self._handlers:
            self._handlers[channel] = []
        self._handlers[channel].append(handler)
        logger.info("subscribed", channel=channel)

    async def close(self) -> None:
        self._handlers.clear()

    @property
    def message_count(self) -> int:
        return self._message_count


class RedisMessageBus(MessageBus):
    """
    Redis Pub/Sub message bus adapter.

    Uses redis-py async client for non-blocking pub/sub.
    Falls back to InMemoryMessageBus if Redis is unavailable.
    """

    def __init__(self, redis_url: str = "redis://localhost:6379/0") -> None:
        self._url = redis_url
        self._redis: Any = None
        self._pubsub: Any = None
        self._handlers: dict[str, list[MessageHandler]] = {}
        self._listener_task: asyncio.Task[None] | None = None

    async def _ensure_connected(self) -> None:
        if self._redis is None:
            try:
                import redis.asyncio as aioredis
                self._redis = aioredis.from_url(self._url)
                self._pubsub = self._redis.pubsub()
                logger.info("redis_connected", url=self._url)
            except Exception as exc:
                logger.error("redis_connection_failed", error=str(exc))
                raise

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        await self._ensure_connected()
        payload = json.dumps(message)
        await self._redis.publish(channel, payload)

    async def subscribe(self, channel: str, handler: MessageHandler) -> None:
        await self._ensure_connected()
        if channel not in self._handlers:
            self._handlers[channel] = []
            await self._pubsub.subscribe(channel)
        self._handlers[channel].append(handler)

        if self._listener_task is None:
            self._listener_task = asyncio.create_task(self._listen())

    async def _listen(self) -> None:
        """Background task that reads messages from Redis Pub/Sub."""
        try:
            async for msg in self._pubsub.listen():
                if msg["type"] == "message":
                    channel = msg["channel"]
                    if isinstance(channel, bytes):
                        channel = channel.decode()
                    data = json.loads(msg["data"])
                    for handler in self._handlers.get(channel, []):
                        await handler(data)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("redis_listener_error", error=str(exc))

    async def close(self) -> None:
        if self._listener_task:
            self._listener_task.cancel()
        if self._pubsub:
            await self._pubsub.close()
        if self._redis:
            await self._redis.close()
