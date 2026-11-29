import uuid

import jwt
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.auth import User
from app.services.realtime_hub import realtime_hub

router = APIRouter(prefix="/ws", tags=["realtime"])


def _authenticate_ws_token(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError):
        return None

    user = db.get(User, user_id)
    if user is None or not user.is_active or not user.is_verified:
        return None
    return user


@router.websocket("/updates")
async def websocket_updates(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> None:
    """Authenticated WebSocket channel pushing job sync and application updates."""
    token = websocket.query_params.get("token")
    user = _authenticate_ws_token(db, token)
    user_id = str(user.id) if user is not None else None
    # Release DB connection back to pool before holding WebSocket open (except shared test sessions)
    if get_settings().app_env != "test":
        db.close()
    if user_id is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await realtime_hub.connect(user_id, websocket)
    try:
        await websocket.send_json({"type": "connected", "user_id": user_id})
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        realtime_hub.disconnect(user_id, websocket)
    except Exception:
        realtime_hub.disconnect(user_id, websocket)
