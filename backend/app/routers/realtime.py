"""
WebSocket endpoint: ws://<host>/api/ws/projects/{project_id}?token=<access token>

Browsers can't set an Authorization header on a WebSocket, so the access token
goes in the query string. The connection is checked exactly like a REST call:
valid, non-revoked token, then the project:view policy.
"""
import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.authorization.engine import can
from app.core.deps import DbSession
from app.core.security import decode_access_token
from app.models import Project, RevokedToken, User
from app.realtime.manager import manager

router = APIRouter(tags=["Realtime"])


def _authenticate(db: Session, token: str, project_id: int) -> tuple[int | None, int]:
    """Returns (user_id, close_code)."""
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError:
        return None, 4401
    if db.get(RevokedToken, payload["jti"]):
        return None, 4401
    user = db.get(User, int(payload["sub"]))
    if user is None:
        return None, 4401
    project = db.get(Project, project_id)
    if project is None or not can(user, "project:view", project, db):
        return None, 4403
    return user.id, 0


@router.websocket("/api/ws/projects/{project_id}")
async def project_updates(ws: WebSocket, project_id: int, db: DbSession, token: str = Query("")):
    user_id, code = _authenticate(db, token, project_id)
    db.close()   # release the DB connection now; the socket may stay open for hours
    if user_id is None:
        await ws.close(code=code)   # 4401 = re-authenticate, 4403 = not allowed
        return

    await manager.connect(project_id, user_id, ws)
    try:
        while True:
            # We don't expect messages from the client; this just keeps the
            # socket open and answers "ping" so proxies don't drop idle sockets.
            if await ws.receive_text() == "ping":
                await ws.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(project_id, ws)
