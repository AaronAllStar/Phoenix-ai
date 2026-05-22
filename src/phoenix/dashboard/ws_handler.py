from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List

import structlog
from fastapi import WebSocket

logger = structlog.get_logger()


class DashboardManager:
    def __init__(self) -> None:
        self._connections: List[WebSocket] = []
        self._event_buffer: List[Dict[str, Any]] = []
        self._max_buffer = 500

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.append(ws)
        logger.info("dashboard.client_connected", total=len(self._connections))

        if self._event_buffer:
            try:
                await ws.send_json({
                    "type": "history",
                    "events": self._event_buffer[-50:],
                })
            except Exception:
                pass

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self._connections:
            self._connections.remove(ws)
        logger.info("dashboard.client_disconnected", total=len(self._connections))

    async def broadcast(self, event: Dict[str, Any]) -> None:
        self._event_buffer.append(event)
        if len(self._event_buffer) > self._max_buffer:
            self._event_buffer = self._event_buffer[-self._max_buffer:]

        dead: List[WebSocket] = []
        for ws in self._connections:
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    async def broadcast_routing_decision(
        self,
        selected: List[str],
        scores: Dict[str, float],
        tenant_id: str,
        request_id: str,
    ) -> None:
        await self.broadcast({
            "type": "routing_decision",
            "request_id": request_id,
            "tenant_id": tenant_id,
            "selected_experts": selected,
            "scores": scores,
        })

    async def broadcast_expert_output(
        self,
        expert_name: str,
        confidence: float,
        latency_ms: float,
        request_id: str,
    ) -> None:
        await self.broadcast({
            "type": "expert_output",
            "request_id": request_id,
            "expert": expert_name,
            "confidence": confidence,
            "latency_ms": latency_ms,
        })

    async def broadcast_guardrail_alert(
        self,
        check_name: str,
        passed: bool,
        reason: str,
        request_id: str,
    ) -> None:
        await self.broadcast({
            "type": "guardrail_alert",
            "request_id": request_id,
            "check": check_name,
            "passed": passed,
            "reason": reason,
        })

    def get_connection_count(self) -> int:
        return len(self._connections)


_dashboard: DashboardManager | None = None


def get_dashboard_manager() -> DashboardManager:
    global _dashboard
    if _dashboard is None:
        _dashboard = DashboardManager()
    return _dashboard
