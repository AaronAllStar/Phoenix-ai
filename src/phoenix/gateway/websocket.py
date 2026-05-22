from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from phoenix.dashboard.ws_handler import get_dashboard_manager

ws_router = APIRouter(tags=["Dashboard WebSocket"])


@ws_router.websocket("/v1/dashboard/live")
async def dashboard_websocket(websocket: WebSocket) -> None:
    manager = get_dashboard_manager()
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket)
