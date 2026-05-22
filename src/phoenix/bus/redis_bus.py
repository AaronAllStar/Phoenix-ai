from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Callable, Coroutine, Dict, List, Optional
import uuid

import structlog
from redis.asyncio import Redis

from phoenix.domain.schemas import BusMessage, MessageType
from phoenix.bus.message_bus import Subscription

logger = structlog.get_logger()

class RedisMessageBus:
    def __init__(self, redis_url: str, stream_name: str = "phoenix_bus_stream"):
        self.redis = Redis.from_url(redis_url, decode_responses=True)
        self.stream_name = stream_name
        self._subscriptions: Dict[str, Subscription] = {}
        self._pending_queries: Dict[str, asyncio.Future[BusMessage]] = {}
        self._running_tasks: List[asyncio.Task] = []
        self._lock = asyncio.Lock()

    async def start(self):
        """Start listening for messages from Redis."""
        task = asyncio.create_task(self._listen_to_stream())
        self._running_tasks.append(task)
        logger.info("bus.redis.started", stream=self.stream_name)

    async def stop(self):
        for task in self._running_tasks:
            task.cancel()
        await self.redis.close()
        logger.info("bus.redis.stopped")

    def subscribe(
        self,
        pattern: str,
        handler: Optional[Callable[[BusMessage], Coroutine[Any, Any, None]]] = None,
        sub_id: Optional[str] = None,
    ) -> Subscription:
        sub_id = sub_id or str(uuid.uuid4())
        sub = Subscription(
            id=sub_id,
            pattern=pattern,
            queue=asyncio.Queue(maxsize=1000),
            handler=handler,
        )
        self._subscriptions[sub_id] = sub
        logger.debug("bus.redis.subscribe", pattern=pattern, sub_id=sub_id)
        return sub

    def unsubscribe(self, sub_id: str) -> None:
        self._subscriptions.pop(sub_id, None)

    async def publish(self, message: BusMessage) -> None:
        """Publish a message to Redis Stream."""
        data = message.model_dump_json()
        await self.redis.xadd(self.stream_name, {"message": data})
        logger.debug("bus.redis.publish", type=message.type.value, id=message.id)

    async def query(
        self,
        source: str,
        target: str,
        payload: Dict[str, Any],
        correlation_id: str,
        timeout_seconds: float = 5.0,
    ) -> BusMessage | None:
        query_id = str(uuid.uuid4())
        loop = asyncio.get_running_loop()
        future: asyncio.Future[BusMessage] = loop.create_future()
        self._pending_queries[query_id] = future

        query_msg = BusMessage(
            type=MessageType.LATERAL_QUERY,
            source_expert=source,
            target_expert=target,
            payload={**payload, "query_id": query_id},
            correlation_id=correlation_id,
        )
        await self.publish(query_msg)

        try:
            return await asyncio.wait_for(future, timeout=timeout_seconds)
        except asyncio.TimeoutError:
            logger.warning("bus.redis.query_timeout", source=source, target=target, query_id=query_id)
            return None
        finally:
            self._pending_queries.pop(query_id, None)

    async def respond(self, query_id: str, response: BusMessage) -> None:
        # In Redis bus, respond is just another publish. 
        # The listener will route it to the pending future if it's on this node.
        await self.publish(response)

    async def _listen_to_stream(self):
        """Listen to Redis Stream and dispatch messages to local subscribers."""
        last_id = "$" # Only new messages
        while True:
            try:
                streams = await self.redis.xread({self.stream_name: last_id}, count=10, block=1000)
                if not streams:
                    continue

                for _, messages in streams:
                    for msg_id, data in messages:
                        last_id = msg_id
                        raw_msg = data.get("message")
                        if not raw_msg:
                            continue
                        
                        bus_msg = BusMessage.model_validate_json(raw_msg)
                        await self._dispatch(bus_msg)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("bus.redis.listen_error", error=str(e))
                await asyncio.sleep(1)

    async def _dispatch(self, message: BusMessage):
        """Dispatch message to local subscriptions and pending queries."""
        # Check pending queries (lateral responses)
        if message.type == MessageType.LATERAL_RESPONSE:
            query_id = message.payload.get("query_id") or message.correlation_id
            future = self._pending_queries.get(query_id)
            if future and not future.done():
                future.set_result(message)
                return

        # Check subscriptions
        import fnmatch
        for sub in self._subscriptions.values():
            if fnmatch.fnmatch(message.type.value, sub.pattern):
                try:
                    sub.queue.put_nowait(message)
                    if sub.handler:
                        asyncio.create_task(sub.handler(message))
                except asyncio.QueueFull:
                    logger.warning("bus.redis.queue_full", sub_id=sub.id)

    async def get_history(self, correlation_id: str) -> List[BusMessage]:
        """Fetch history from Redis Stream (this is slow for large streams)."""
        messages = await self.redis.xrange(self.stream_name)
        results = []
        for _, data in messages:
            raw = data.get("message")
            if raw:
                msg = BusMessage.model_validate_json(raw)
                if msg.correlation_id == correlation_id:
                    results.append(msg)
        return results
