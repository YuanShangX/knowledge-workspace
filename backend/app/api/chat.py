from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select

from app.api.deps import DB, Current
from app.core.session import session_factory
from app.models import ChatMessage, ChatSession
from app.schemas.chat import Ask, ChatInfo, Title
from app.services import chat, storage
from app.services.owned import owned

router = APIRouter(prefix="/chats", tags=["AI 伴学"])


@router.get("")
async def list_chats(db: DB, user: Current) -> list[ChatInfo]:
    return list(
        await db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == user.id)
            .order_by(ChatSession.updated_at.desc())
        )
    )


@router.post("", status_code=201)
async def create(db: DB, user: Current, data: Title) -> ChatInfo:
    return await chat.new_chat(db, user.id, data.title)


@router.patch("/{key}")
async def rename(db: DB, user: Current, key: int, data: Title) -> ChatInfo:
    item = await owned(db, ChatSession, key, user.id)
    item.title = data.title
    await db.commit()
    await db.refresh(item)
    return item


@router.get("/{key}/messages")
async def history(db: DB, user: Current, key: int):
    return await chat.messages(db, user.id, key)


@router.get("/{key}/images/{ident}")
async def screenshot(db: DB, user: Current, key: int, ident: int):
    await owned(db, ChatSession, key, user.id)
    path = await db.scalar(
        select(ChatMessage.cropped_image_path).where(
            ChatMessage.id == ident, ChatMessage.session_id == key
        )
    )
    if not path:
        raise HTTPException(404, "截图不存在")
    return FileResponse(storage.existing(user.id, path), media_type="image/png")


@router.post("/{key}/stream")
async def stream(db: DB, user: Current, key: int, data: Ask, request: Request):
    item = await chat.validate_turn(db, user.id, key, data)
    await db.commit()
    return StreamingResponse(
        chat.stream(item, data, session_factory(), request.app.state.checkpoints),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache, no-store"},
    )
