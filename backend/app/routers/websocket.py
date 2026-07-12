"""WebSocket Router for Real-time Updates"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.services.realtime_service import manager

router = APIRouter(prefix="/ws", tags=["WebSocket"])

@router.websocket("/live")
async def websocket_endpoint(websocket: WebSocket):
    """
    ## Live WebSocket Connection

    Connects to receive real-time updates for:
    - Ticket creation/updates
    - Aura boost events
    - Department metrics changes
    """
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, handle ping/pong
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
