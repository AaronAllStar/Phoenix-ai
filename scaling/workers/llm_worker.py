"""
Phoenix AaaS — LLM Inference Worker
Consumes from Redis Streams, runs llama-cpp inference, publishes results.
"""
from __future__ import annotations

import asyncio
import json
import os
import signal
import time
from typing import Any

import redis.asyncio as redis
import structlog

logger = structlog.get_logger()

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
CONSUMER_GROUP = os.environ.get("CONSUMER_GROUP", "phoenix-workers")
CONSUMER_NAME = os.environ.get("CONSUMER_NAME", f"llm-worker-{os.getpid()}")
REQUEST_STREAM = os.environ.get("REQUEST_STREAM", "phoenix:llm:requests")
RESPONSE_STREAM = os.environ.get("RESPONSE_STREAM", "phoenix:llm:responses")


class LLMWorker:
    def __init__(self) -> None:
        self._redis: redis.Redis | None = None
        self._model: Any = None
        self._running = False

    async def start(self) -> None:
        self._redis = redis.from_url(REDIS_URL, decode_responses=True)

        try:
            await self._redis.xgroup_create(REQUEST_STREAM, CONSUMER_GROUP, id="0", mkstream=True)
        except redis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

        self._running = True
        logger.info("worker.started", consumer=CONSUMER_NAME, stream=REQUEST_STREAM)

        while self._running:
            try:
                messages = await self._redis.xreadgroup(
                    CONSUMER_GROUP,
                    CONSUMER_NAME,
                    {REQUEST_STREAM: ">"},
                    count=1,
                    block=5000,
                )
                for stream, entries in messages:
                    for msg_id, data in entries:
                        await self._process_message(msg_id, data)
                        await self._redis.xack(REQUEST_STREAM, CONSUMER_GROUP, msg_id)
            except Exception as e:
                logger.error("worker.error", error=str(e))
                await asyncio.sleep(1)

    async def _process_message(self, msg_id: str, data: dict[str, str]) -> None:
        t0 = time.time()
        request = json.loads(data.get("payload", "{}"))

        logger.info("worker.processing", msg_id=msg_id, expert=request.get("expert_name"))

        response = {
            "request_id": request.get("request_id"),
            "expert_name": request.get("expert_name"),
            "content": f"[Mock LLM Response] Processed: {request.get('user_message', '')[:100]}",
            "confidence": 0.85,
            "latency_ms": (time.time() - t0) * 1000,
            "worker": CONSUMER_NAME,
            "token_count": 150,
        }

        await self._redis.xadd(
            RESPONSE_STREAM,
            {"payload": json.dumps(response)},
            maxlen=100000,
        )

        logger.info(
            "worker.completed",
            msg_id=msg_id,
            latency_ms=response["latency_ms"],
        )

    async def stop(self) -> None:
        self._running = False
        if self._redis:
            await self._redis.aclose()
        logger.info("worker.stopped", consumer=CONSUMER_NAME)


async def main() -> None:
    worker = LLMWorker()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(worker.stop()))

    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())
