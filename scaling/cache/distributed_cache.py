"""
Phoenix AaaS — Distributed Cache Layer
Caches embeddings, aggregation results, and KV pairs for inference acceleration.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any

import redis.asyncio as redis
import structlog

logger = structlog.get_logger()


class DistributedCache:
    def __init__(self, redis_url: str = "redis://localhost:6379/0") -> None:
        self._redis = redis.from_url(redis_url, decode_responses=True)
        self._prefix = "phoenix:cache"

    def _key(self, namespace: str, key: str) -> str:
        return f"{self._prefix}:{namespace}:{key}"

    @staticmethod
    def _hash(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    # ── Embedding Cache ─────────────────────────────────────────────

    async def get_embedding(self, text: str) -> list[float] | None:
        key = self._key("embedding", self._hash(text))
        cached = await self._redis.get(key)
        if cached:
            logger.debug("cache.embedding_hit", key=key[:20])
            return json.loads(cached)
        return None

    async def set_embedding(self, text: str, embedding: list[float], ttl: int = 86400) -> None:
        key = self._key("embedding", self._hash(text))
        await self._redis.setex(key, ttl, json.dumps(embedding))

    async def get_embedding_batch(self, texts: list[str]) -> dict[str, list[float]]:
        keys = [self._key("embedding", self._hash(t)) for t in texts]
        values = await self._redis.mget(keys)
        result = {}
        for text, val in zip(texts, values):
            if val:
                result[text] = json.loads(val)
        return result

    async def set_embedding_batch(self, embeddings: dict[str, list[float]], ttl: int = 86400) -> None:
        pipe = self._redis.pipeline()
        for text, emb in embeddings.items():
            key = self._key("embedding", self._hash(text))
            pipe.setex(key, ttl, json.dumps(emb))
        await pipe.execute()

    # ── Aggregation Cache ───────────────────────────────────────────

    async def get_aggregation(self, signal_hash: str, tenant_id: str) -> dict[str, Any] | None:
        key = self._key(f"agg:{tenant_id}", signal_hash)
        cached = await self._redis.get(key)
        if cached:
            logger.debug("cache.aggregation_hit", key=key[:30])
            return json.loads(cached)
        return None

    async def set_aggregation(
        self, signal_hash: str, tenant_id: str, result: dict[str, Any], ttl: int = 3600
    ) -> None:
        key = self._key(f"agg:{tenant_id}", signal_hash)
        await self._redis.setex(key, ttl, json.dumps(result, default=str))

    # ── Expert Response Cache ───────────────────────────────────────

    async def get_expert_response(
        self, expert_name: str, input_hash: str
    ) -> dict[str, Any] | None:
        key = self._key(f"expert:{expert_name}", input_hash)
        cached = await self._redis.get(key)
        if cached:
            return json.loads(cached)
        return None

    async def set_expert_response(
        self, expert_name: str, input_hash: str, response: dict[str, Any], ttl: int = 1800
    ) -> None:
        key = self._key(f"expert:{expert_name}", input_hash)
        await self._redis.setex(key, ttl, json.dumps(response, default=str))

    # ── Cache Stats ─────────────────────────────────────────────────

    async def get_stats(self) -> dict[str, Any]:
        info = await self._redis.info("stats")
        keyspace = await self._redis.info("keyspace")
        cache_keys = await self._redis.keys(f"{self._prefix}:*")
        return {
            "total_cache_keys": len(cache_keys),
            "hit_rate": info.get("keyspace_hit_rate", 0),
            "memory_used": info.get("used_memory_human", "N/A"),
            "keyspaces": keyspace,
        }

    async def invalidate_tenant(self, tenant_id: str) -> int:
        pattern = f"{self._prefix}:*:{tenant_id}:*"
        keys = await self._redis.keys(pattern)
        if keys:
            return await self._redis.delete(*keys)
        return 0

    async def close(self) -> None:
        await self._redis.aclose()


_cache: DistributedCache | None = None


def get_distributed_cache() -> DistributedCache:
    global _cache
    if _cache is None:
        _cache = DistributedCache()
    return _cache
