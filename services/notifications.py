"""Notification persistence and authenticated real-time WebSocket broadcaster."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Dict, Set

from fastapi import WebSocket
from sqlalchemy.orm import Session

from backend.models import Notification


class NotificationHub:
    """In-memory per-user WebSocket registry for real-time updates."""

    def __init__(self) -> None:
        self._connections: Dict[int, Set[WebSocket]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, user_id: int, ws: WebSocket) -> None:
        self._loop = asyncio.get_running_loop()
        await ws.accept()
        self._connections[user_id].add(ws)

    def disconnect(self, user_id: int, ws: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if conns and ws in conns:
            conns.remove(ws)
            if not conns:
                del self._connections[user_id]

    async def send_to_user(self, user_id: int, payload: dict) -> None:
        conns = list(self._connections.get(user_id, ()))
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(user_id, ws)

    def dispatch_nowait(self, user_id: int, payload: dict) -> None:
        if not self._connections.get(user_id):
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.send_to_user(user_id, payload))
        except RuntimeError:
            if self._loop and self._loop.is_running():
                asyncio.run_coroutine_threadsafe(self.send_to_user(user_id, payload), self._loop)


hub = NotificationHub()


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    kind: str = "info",
    complaint_code: str | None = None,
) -> Notification:
    note = Notification(
        user_id=user_id,
        title=title[:160],
        message=message[:1000],
        kind=kind,
        complaint_code=complaint_code,
        is_read=False,
    )
    db.add(note)
    db.flush()
    hub.dispatch_nowait(
        user_id,
        {
            "event": "notification",
            "data": {
                "id": note.id,
                "title": note.title,
                "message": note.message,
                "kind": note.kind,
                "complaint_code": note.complaint_code,
                "is_read": note.is_read,
                "created_at": note.created_at.isoformat() if note.created_at else None,
            },
        },
    )
    return note
