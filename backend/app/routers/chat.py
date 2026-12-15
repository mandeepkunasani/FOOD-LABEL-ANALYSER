"""Per-scan nutrition chatbot. Replies stream to the browser as Server-Sent Events and are saved."""
import json
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select

from ..config import get_settings
from ..database import SessionLocal
from ..deps import DB, CurrentUser
from ..limiter import limiter, user_or_ip
from ..models import ChatMessage
from ..schemas import ChatIn, ChatMessageOut
from ..services.ai import AIError, ChatTurn, get_provider
from ..services.ai.prompts import CHAT_SYSTEM
from .scans import _own_scan, serialize

router = APIRouter(prefix="/api/scans", tags=["chat"])
HISTORY_TURNS = 12


@router.get("/{scan_id}/chat", response_model=list[ChatMessageOut])
def history(scan_id: uuid.UUID, user: CurrentUser, db: DB) -> list[ChatMessage]:
    scan = _own_scan(db, user, scan_id)
    return list(db.scalars(select(ChatMessage).where(ChatMessage.scan_id == scan.id).order_by(ChatMessage.created_at)))


@router.delete("/{scan_id}/chat", status_code=204)
def clear(scan_id: uuid.UUID, user: CurrentUser, db: DB) -> None:
    scan = _own_scan(db, user, scan_id)
    db.execute(delete(ChatMessage).where(ChatMessage.scan_id == scan.id))
    db.commit()


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/{scan_id}/chat")
@limiter.limit("15/minute", key_func=user_or_ip)
async def ask(scan_id: uuid.UUID, body: ChatIn, request: Request, user: CurrentUser, db: DB) -> StreamingResponse:
    scan = _own_scan(db, user, scan_id)
    since = datetime.now(UTC) - timedelta(days=1)
    used = db.scalar(
        select(func.count()).select_from(ChatMessage).where(ChatMessage.user_id == user.id, ChatMessage.role == "user", ChatMessage.created_at >= since)
    ) or 0
    if used >= get_settings().chat_daily_limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Daily chat limit reached. Try again tomorrow.")

    detail = serialize(scan, user, has_image=False)
    context = {k: detail[k] for k in ("product_name", "brand", "score", "band", "nova_group", "summary", "ingredients",
                                      "allergens", "may_contain", "nutrition_per_100", "traffic_lights", "personal_alerts",
                                      "positives", "concerns")}
    profile = {"allergies": [], "diet": "none", "conditions": []}
    if user.health:
        profile = {"allergies": user.health.allergies, "diet": user.health.diet, "conditions": user.health.conditions,
                   "avoid": user.health.avoid_ingredients}
    system = CHAT_SYSTEM.format(analysis=json.dumps(context, default=str)[:24000], profile=json.dumps(profile))
    past = list(db.scalars(select(ChatMessage).where(ChatMessage.scan_id == scan.id).order_by(ChatMessage.created_at.desc()).limit(HISTORY_TURNS)))[::-1]
    turns = [ChatTurn(m.role, m.content) for m in past]

    user_msg = ChatMessage(scan_id=scan.id, user_id=user.id, role="user", content=body.message)
    db.add(user_msg)
    db.commit()
    scan_pk, user_pk, user_msg_id = scan.id, user.id, str(user_msg.id)

    async def stream():
        yield _sse("start", {"user_message_id": user_msg_id})
        parts: list[str] = []
        try:
            async for chunk in get_provider().chat_stream(system, turns, body.message):
                parts.append(chunk)
                yield _sse("delta", {"text": chunk})
        except AIError as e:
            yield _sse("error", {"message": str(e), "code": e.code})
        reply = "".join(parts).strip()
        if reply:
            # The request's DB session is closed by now; use a fresh one.
            with SessionLocal() as s:
                msg = ChatMessage(scan_id=scan_pk, user_id=user_pk, role="assistant", content=reply)
                s.add(msg)
                s.commit()
                yield _sse("done", {"id": str(msg.id), "content": reply})
        elif not parts:
            yield _sse("done", {"id": None, "content": ""})

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
