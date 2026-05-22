from __future__ import annotations

from typing import Any

import redis.asyncio as redis

from phoenix.config import get_settings

_pool: redis.ConnectionPool | None = None
_client: redis.Redis | None = None


def get_redis_pool() -> redis.ConnectionPool:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = redis.ConnectionPool.from_url(
            settings.redis.url,
            max_connections=settings.redis.max_connections,
            decode_responses=True,
        )
    return _pool


def get_redis_client() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis(connection_pool=get_redis_pool())
    return _client


async def close_redis() -> None:
    global _client, _pool
    if _client is not None:
        await _client.aclose()
        _client = None
    if _pool is not None:
        await _pool.aclose()
        _pool = None
