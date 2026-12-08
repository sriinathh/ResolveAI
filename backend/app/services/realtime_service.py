import asyncio
import logging
from collections import defaultdict
from typing import Any
from fastapi import WebSocket
from ..models import User
from .ticket_service import require_ticket

logger = logging.getLogger("resolveai.realtime")


class TicketConnectionManager:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.connections: dict[int, dict[WebSocket, dict[str, Any]]] = defaultdict(dict)

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    async def add(self, ticket_id: int, websocket: WebSocket, user: Any, db: Any) -> None:
        self.connections[ticket_id][websocket] = {"id": user.id, "name": user.full_name, "role": user.role.value, "db": db}

    def remove(self, ticket_id: int, websocket: WebSocket) -> None:
        subscribers = self.connections.get(ticket_id)
        if not subscribers:
            return
        subscribers.pop(websocket, None)
        if not subscribers:
            self.connections.pop(ticket_id, None)

    async def broadcast(self, ticket_id: int, event: dict[str, Any], exclude: WebSocket | None = None) -> None:
        subscribers = self.connections.get(ticket_id, {})
        failed = []
        for connection, subscriber in list(subscribers.items()):
            if connection is exclude:
                continue
            try:
                current_user=subscriber["db"].query(User).filter_by(id=subscriber["id"],is_active=True).first()
                if current_user is None:
                    await connection.close(code=4401,reason="User is no longer active")
                    self.remove(ticket_id,connection)
                    continue
                subscriber["db"].expire(current_user,["teams"])
                require_ticket(subscriber["db"],current_user,ticket_id)
                await connection.send_json(event)
            except Exception:
                try:await connection.close(code=4403,reason="You can no longer access this ticket")
                except Exception:pass
                self.remove(ticket_id,connection)

    async def close_all(self) -> None:
        for ticket_id, subscribers in list(self.connections.items()):
            for connection in list(subscribers):
                try:
                    await connection.close(code=1001, reason="Server is shutting down")
                except Exception:
                    pass
                self.remove(ticket_id, connection)

    def publish(self, ticket_id: int, event: dict[str, Any]) -> None:
        loop = self.loop
        if loop is None or loop.is_closed() or not loop.is_running():
            return
        loop.call_soon_threadsafe(asyncio.create_task, self.broadcast(ticket_id, event))


ticket_connections = TicketConnectionManager()


class UserNotificationConnectionManager:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.connections: dict[int, set[WebSocket]] = defaultdict(set)

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    async def add(self, user_id: int, websocket: WebSocket) -> None:
        self.connections[user_id].add(websocket)

    def remove(self, user_id: int, websocket: WebSocket) -> None:
        subscribers = self.connections.get(user_id)
        if subscribers is None:
            return
        subscribers.discard(websocket)
        if not subscribers:
            self.connections.pop(user_id, None)

    async def publish_async(self, user_id: int, event: dict[str, Any]) -> None:
        failed=[]
        for connection in list(self.connections.get(user_id, set())):
            try:
                await connection.send_json(event)
            except Exception:
                failed.append(connection)
        for connection in failed:
            self.remove(user_id, connection)

    def publish(self, user_id: int, event: dict[str, Any]) -> None:
        loop=self.loop
        if loop is None or loop.is_closed() or not loop.is_running():
            return
        loop.call_soon_threadsafe(asyncio.create_task,self.publish_async(user_id,event))

    async def close_all(self) -> None:
        for user_id, subscribers in list(self.connections.items()):
            for connection in list(subscribers):
                try:
                    await connection.close(code=1001,reason="Server is shutting down")
                except Exception:
                    pass
                self.remove(user_id,connection)


user_notification_connections = UserNotificationConnectionManager()


def publish_notification(notification: Any) -> None:
    user_notification_connections.publish(notification.user_id,{"type":"notification","notification_id":notification.id,"ticket_id":notification.ticket_id,"title":notification.title,"message":notification.message,"created_at":notification.created_at.isoformat() if notification.created_at else None})
