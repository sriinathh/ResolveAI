import asyncio
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from ..config import settings
from ..core.security import decode_access_token
from ..database import get_db
from ..models import User
from ..services.realtime_service import ticket_connections, user_notification_connections
from ..services.ticket_service import require_ticket

router = APIRouter(tags=["realtime"])


def _origin_allowed(websocket: WebSocket) -> bool:
    origin=websocket.headers.get("origin")
    if not origin:
        return True
    allowed={settings.frontend_url}
    if settings.environment!="production":
        allowed.update({"http://localhost:5173","http://127.0.0.1:5173"})
    return origin in allowed


async def _authenticated_user(websocket: WebSocket, db: Session) -> User | None:
    try:
        auth_message=await asyncio.wait_for(websocket.receive_json(),timeout=10)
        if not isinstance(auth_message,dict) or auth_message.get("type")!="authenticate":
            await websocket.close(code=4401,reason="Authentication is required")
            return None
        subject=decode_access_token(str(auth_message.get("token",""))).get("sub","")
        user=db.get(User,int(subject))
    except (asyncio.TimeoutError,ValueError,TypeError):
        await websocket.close(code=4401,reason="Invalid or expired access token")
        return None
    if not user or not user.is_active:
        await websocket.close(code=4401,reason="User is inactive or no longer exists")
        return None
    return user


@router.websocket("/api/ws/tickets/{ticket_id}")
async def ticket_websocket(websocket: WebSocket,ticket_id: int,db: Session=Depends(get_db)):
    if not _origin_allowed(websocket):
        await websocket.close(code=4403,reason="Origin is not allowed")
        return
    await websocket.accept()
    user=None;registered=False
    try:
        user=await _authenticated_user(websocket,db)
        if not user:return
        try:
            require_ticket(db,user,ticket_id)
        except HTTPException:
            await websocket.close(code=4403,reason="You cannot access this ticket")
            return
        await ticket_connections.add(ticket_id,websocket,user,db);registered=True
        await websocket.send_json({"type":"connected","ticket_id":ticket_id})
        while True:
            event=await websocket.receive_json()
            if not isinstance(event,dict) or event.get("type")!="typing":
                await websocket.close(code=1008,reason="Unsupported event")
                break
            await ticket_connections.broadcast(ticket_id,{"type":"typing","ticket_id":ticket_id,"user_id":user.id,"name":user.full_name,"active":bool(event.get("active"))},exclude=websocket)
    except WebSocketDisconnect:
        pass
    finally:
        if registered:ticket_connections.remove(ticket_id,websocket)


@router.websocket("/api/ws/notifications")
async def notification_websocket(websocket: WebSocket,db: Session=Depends(get_db)):
    if not _origin_allowed(websocket):
        await websocket.close(code=4403,reason="Origin is not allowed")
        return
    await websocket.accept()
    user=None;registered=False
    try:
        user=await _authenticated_user(websocket,db)
        if not user:return
        await user_notification_connections.add(user.id,websocket);registered=True
        await websocket.send_json({"type":"connected"})
        while True:
            event=await websocket.receive_json()
            if not isinstance(event,dict) or event.get("type")!="ping":
                await websocket.close(code=1008,reason="Unsupported event")
                break
            await websocket.send_json({"type":"pong"})
    except WebSocketDisconnect:
        pass
    finally:
        if registered:user_notification_connections.remove(user.id,websocket)
