"""
WebSocket connection manager for live updates.

Every open project page holds one WebSocket. When something changes in a
project, the server sends a small event ("task.updated", ...) to every socket
watching that project, and the page reloads the affected data.

Events carry only ids and a summary, never full objects. Each client then
re-fetches through the normal REST API, so all PBAC checks still apply and
nobody can receive data they're not allowed to see.

Limitation: connections live in this process's memory. With several backend
instances you'd publish events through Redis pub/sub so every instance can
forward them to its own sockets.
"""
import logging
from collections import defaultdict

from fastapi import WebSocket

logger = logging.getLogger("app.realtime")


class ConnectionManager:
    def __init__(self):
        # project_id -> {websocket: user_id}
        self.rooms: dict[int, dict[WebSocket, int]] = defaultdict(dict)

    async def connect(self, project_id: int, user_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self.rooms[project_id][ws] = user_id
        logger.info("WS connect project=%s user=%s (%s open)", project_id, user_id, len(self.rooms[project_id]))

    def disconnect(self, project_id: int, ws: WebSocket) -> None:
        self.rooms.get(project_id, {}).pop(ws, None)
        if not self.rooms.get(project_id):
            self.rooms.pop(project_id, None)

    async def broadcast(self, project_id: int, event: dict) -> None:
        for ws in list(self.rooms.get(project_id, {})):
            try:
                await ws.send_json(event)
            except Exception:  # client went away without closing cleanly
                self.disconnect(project_id, ws)

    async def kick_user(self, project_id: int, user_id: int) -> None:
        """Close a removed member's sockets so they stop receiving events."""
        for ws, uid in list(self.rooms.get(project_id, {}).items()):
            if uid == user_id:
                self.disconnect(project_id, ws)
                try:
                    await ws.close(code=4403, reason="No longer a project member")
                except Exception:
                    pass


manager = ConnectionManager()


def event(event_type: str, project_id: int, actor, summary: str = "", **data) -> dict:
    return {
        "type": event_type,
        "project_id": project_id,
        "actor": {"id": actor.id, "name": actor.name},
        "summary": summary,
        **data,
    }
