"""Real-time Broadcasting Service
Uses FastAPI WebSockets + Supabase Realtime for live updates
"""
import json
import asyncio
from typing import List, Dict, Any
from fastapi import WebSocket
from app.core.database import supabase

class ConnectionManager:
    """Manages WebSocket connections for live dashboard updates"""

    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        async with self._lock:
            self.active_connections.append(websocket)

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        """Broadcast message to all connected clients"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)

        # Clean up dead connections
        async with self._lock:
            for conn in disconnected:
                if conn in self.active_connections:
                    self.active_connections.remove(conn)

    async def broadcast_ticket_update(self, ticket_id: str, update_type: str, data: Dict):
        """Broadcast ticket-specific updates"""
        await self.broadcast({
            "type": "ticket_update",
            "ticket_id": ticket_id,
            "update_type": update_type,
            "data": data,
            "timestamp": asyncio.get_event_loop().time()
        })

    async def broadcast_aura_boost(self, ticket_id: str, new_score: int, boost_count: int):
        """Broadcast aura score changes"""
        await self.broadcast({
            "type": "aura_boost",
            "ticket_id": ticket_id,
            "new_aura_score": new_score,
            "boost_count": boost_count,
            "timestamp": asyncio.get_event_loop().time()
        })

    async def broadcast_metrics_update(self, metrics: Dict[str, Any]):
        """Broadcast dashboard metrics updates"""
        await self.broadcast({
            "type": "metrics_update",
            "metrics": metrics,
            "timestamp": asyncio.get_event_loop().time()
        })

# Global connection manager instance
manager = ConnectionManager()
