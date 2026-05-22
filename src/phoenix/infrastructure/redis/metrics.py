from __future__ import annotations

import time
from typing import Any, Dict

import structlog

from phoenix.infrastructure.redis.client import get_redis_client

logger = structlog.get_logger()


class MetricsCollector:
    def __init__(self) -> None:
        self._local_counters: Dict[str, float] = {}
        self._local_timers: Dict[str, list[float]] = {}

    async def record_inference(
        self,
        expert_name: str,
        latency_ms: float,
        tokens: int,
        tenant_id: str,
    ) -> None:
        try:
            r = get_redis_client()
            pipe = r.pipeline()
            now = int(time.time())

            pipe.hincrby(f"metrics:expert:{expert_name}:calls", "total", 1)
            pipe.hincrbyfloat(f"metrics:expert:{expert_name}:latency", "total_ms", latency_ms)
            pipe.hincrby(f"metrics:expert:{expert_name}:tokens", "total", tokens)
            pipe.hincrby(f"metrics:tenant:{tenant_id}:calls", expert_name, 1)
            pipe.lpush(f"metrics:expert:{expert_name}:recent_latency", latency_ms)
            pipe.ltrim(f"metrics:expert:{expert_name}:recent_latency", 0, 99)
            pipe.zadd(f"metrics:timeline", {f"{now}:{expert_name}": now})
            pipe.zremrangebyscore("metrics:timeline", 0, now - 86400)

            await pipe.execute()
        except Exception as e:
            logger.warning("metrics.record_failed", error=str(e))

    async def record_routing_decision(
        self,
        selected: list[str],
        scores: Dict[str, float],
        tenant_id: str,
    ) -> None:
        try:
            r = get_redis_client()
            pipe = r.pipeline()
            for expert in selected:
                pipe.hincrby("metrics:routing:selection_count", expert, 1)
            pipe.hincrby(f"metrics:tenant:{tenant_id}:routing", "total", 1)
            await pipe.execute()
        except Exception as e:
            logger.warning("metrics.routing_record_failed", error=str(e))

    async def get_expert_stats(self, expert_name: str) -> Dict[str, Any]:
        try:
            r = get_redis_client()
            calls = await r.hgetall(f"metrics:expert:{expert_name}:calls")
            latency = await r.hgetall(f"metrics:expert:{expert_name}:latency")
            tokens = await r.hgetall(f"metrics:expert:{expert_name}:tokens")
            recent = await r.lrange(f"metrics:expert:{expert_name}:recent_latency", 0, -1)

            total_calls = int(calls.get("total", 0))
            total_latency = float(latency.get("total_ms", 0))
            avg_latency = total_latency / total_calls if total_calls > 0 else 0

            return {
                "expert": expert_name,
                "total_calls": total_calls,
                "total_latency_ms": total_latency,
                "avg_latency_ms": round(avg_latency, 2),
                "total_tokens": int(tokens.get("total", 0)),
                "recent_latencies": [float(x) for x in recent[:10]],
            }
        except Exception as e:
            logger.warning("metrics.get_stats_failed", error=str(e))
            return {"expert": expert_name, "error": str(e)}

    async def get_system_stats(self) -> Dict[str, Any]:
        try:
            r = get_redis_client()
            routing = await r.hgetall("metrics:routing:selection_count")
            experts = list(routing.keys()) if routing else []

            stats = {}
            for expert in experts:
                stats[expert] = await self.get_expert_stats(expert)

            return {
                "expert_stats": stats,
                "routing_distribution": {k: int(v) for k, v in routing.items()},
            }
        except Exception as e:
            logger.warning("metrics.system_stats_failed", error=str(e))
            return {"error": str(e)}


_metrics: MetricsCollector | None = None


def get_metrics() -> MetricsCollector:
    global _metrics
    if _metrics is None:
        _metrics = MetricsCollector()
    return _metrics
