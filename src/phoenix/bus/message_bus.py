from __future__ import annotations

import asyncio
import fnmatch
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, List, Optional

import structlog

from phoenix.domain.schemas import BusMessage, MessageType

logger = structlog.get_logger()

DOMAIN_TOPICS = {
    "executive": "expert.executive_assistant.*",
    "logistics": "expert.logistics.*",
    "data": "expert.data_analysis.*",
    "risk": "expert.risk_compliance.*",
    "strategic": "expert.strategic_planning.*",
    "guardrail": "guardrail.*",
    "memory": "memory.*",
    "dashboard": "dashboard.*",
}


@dataclass
class Subscription:
    id: str
    pattern: str
    queue: asyncio.Queue[BusMessage]
    handler: Optional[Callable[[BusMessage], Coroutine[Any, Any, None]]] = None


class MessageBus:
    def __init__(self, max_queue_size: int = 200) -> None:
        self._subscriptions: dict[str, list[Subscription]] = defaultdict(list)
        self._history: list[BusMessage] = []
        self._pending_queries: dict[str, asyncio.Future[BusMessage]] = {}
        self._lock = asyncio.Lock()
        self._max_queue_size = max_queue_size
        self._publish_count = 0
        self._deliver_count = 0

    def subscribe(
        self,
        pattern: str,
        handler: Optional[Callable[[BusMessage], Coroutine[Any, Any, None]]] = None,
        sub_id: Optional[str] = None,
    ) -> Subscription:
        import uuid as _uuid

        sub = Subscription(
            id=sub_id or str(_uuid.uuid4()),
            pattern=pattern,
            queue=asyncio.Queue(maxsize=self._max_queue_size),
            handler=handler,
        )
        self._subscriptions[pattern].append(sub)
        logger.debug("bus.subscribe", pattern=pattern, sub_id=sub.id)
        return sub

    def unsubscribe(self, sub_id: str) -> None:
        for pattern, subs in self._subscriptions.items():
            self._subscriptions[pattern] = [s for s in subs if s.id != sub_id]

    async def publish(self, message: BusMessage) -> None:
        async with self._lock:
            self._history.append(message)
            self._publish_count += 1

        delivered = 0
        for pattern, subs in self._subscriptions.items():
            if self._matches(pattern, message.type.value):
                for sub in subs:
                    try:
                        sub.queue.put_nowait(message)
                        delivered += 1
                    except asyncio.QueueFull:
                        logger.warning(
                            "bus.queue_full",
                            pattern=pattern,
                            sub_id=sub.id,
                            message_type=message.type.value,
                        )
        self._deliver_count += delivered
        logger.debug(
            "bus.publish",
            message_type=message.type.value,
            source=message.source_expert,
            target=message.target_expert,
            delivered=delivered,
        )

    async def query(
        self,
        source: str,
        target: str,
        payload: dict[str, Any],
        correlation_id: str,
        timeout_seconds: float = 5.0,
    ) -> BusMessage | None:
        import uuid as _uuid

        query_id = str(_uuid.uuid4())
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
            response = await asyncio.wait_for(future, timeout=timeout_seconds)
            return response
        except asyncio.TimeoutError:
            logger.warning(
                "bus.lateral_query_timeout",
                source=source,
                target=target,
                query_id=query_id,
            )
            await self.publish(
                BusMessage(
                    type=MessageType.DASHBOARD_EVENT,
                    source_expert="system",
                    payload={
                        "event": "lateral_query_timeout",
                        "source": source,
                        "target": target,
                        "query_id": query_id,
                    },
                    correlation_id=correlation_id,
                )
            )
            return None
        finally:
            self._pending_queries.pop(query_id, None)

    async def respond(self, query_id: str, response: BusMessage) -> None:
        future = self._pending_queries.get(query_id)
        if future and not future.done():
            future.set_result(response)

    def get_history(
        self, correlation_id: Optional[str] = None, message_type: Optional[MessageType] = None
    ) -> list[BusMessage]:
        results = self._history
        if correlation_id:
            results = [m for m in results if m.correlation_id == correlation_id]
        if message_type:
            results = [m for m in results if m.type == message_type]
        return results

    def get_conversation_graph(self, correlation_id: str) -> dict[str, Any]:
        messages = self.get_history(correlation_id)
        graph: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"sent": 0, "received": 0, "messages": []}
        )
        for msg in messages:
            if msg.type in (MessageType.LATERAL_QUERY, MessageType.LATERAL_RESPONSE):
                graph[msg.source_expert]["sent"] += 1
                if msg.target_expert:
                    graph[msg.target_expert]["received"] += 1
                graph[msg.source_expert]["messages"].append(
                    {
                        "type": msg.type.value,
                        "target": msg.target_expert,
                        "timestamp": msg.timestamp.isoformat(),
                    }
                )
        return dict(graph)

    def get_stats(self) -> dict[str, Any]:
        return {
            "total_published": self._publish_count,
            "total_delivered": self._deliver_count,
            "history_size": len(self._history),
            "active_subscriptions": sum(len(s) for s in self._subscriptions.values()),
            "pending_queries": len(self._pending_queries),
        }

    @staticmethod
    def _matches(pattern: str, topic: str) -> bool:
        return fnmatch.fnmatch(topic, pattern)

    def clear_history(self) -> None:
        self._history.clear()


_bus_instance: MessageBus | RedisMessageBus | None = None


def get_message_bus() -> MessageBus | RedisMessageBus:
    global _bus_instance
    if _bus_instance is None:
        from phoenix.config import get_settings
        settings = get_settings()
        if settings.routing.bus_type == "redis":
            from phoenix.bus.redis_bus import RedisMessageBus
            _bus_instance = RedisMessageBus(redis_url=settings.redis.url)
        else:
            _bus_instance = MessageBus()
    return _bus_instance
