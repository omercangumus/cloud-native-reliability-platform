"""
WebSocket Router — Real-time telemetry streaming.

Provides a WebSocket endpoint that streams telemetry events
in real time to connected clients.
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.infrastructure.telemetry.processing_engine import ProcessingEngine

router = APIRouter()


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._connections = [c for c in self._connections if c is not ws]

    async def broadcast(self, message: dict[str, object]) -> None:
        dead: list[WebSocket] = []
        for conn in self._connections:
            try:
                await conn.send_json(message)
            except Exception:
                dead.append(conn)
        for d in dead:
            self.disconnect(d)

    @property
    def active_count(self) -> int:
        return len(self._connections)


_manager = ConnectionManager()


@router.websocket("/ws/telemetry")
async def telemetry_stream(websocket: WebSocket) -> None:
    """
    WebSocket endpoint for real-time telemetry streaming.

    Sends processing engine stats every second to connected clients.
    """
    await _manager.connect(websocket)
    try:
        while True:
            container = websocket.app.state.container
            engine = container.resolve(ProcessingEngine)
            stats = engine.stats

            await websocket.send_json({
                "type": "engine_stats",
                "data": stats,
            })

            # Wait for 1 second or until client sends a message
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=1.0)
            except asyncio.TimeoutError:
                pass

    except WebSocketDisconnect:
        _manager.disconnect(websocket)
    except Exception:
        _manager.disconnect(websocket)
