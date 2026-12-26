import asyncio
import base64
import json
import logging
from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

from fastapi import HTTPException
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatMessage, ChatSession, Document
from app.schemas.chat import Ask
from app.services import storage
from app.services.library import require_folder
from app.services.owned import owned

log = logging.getLogger(__name__)
_busy: set[int] = set()


async def new_chat(db: AsyncSession, uid: int, title: str):
    chat = ChatSession(user_id=uid, title=title, thread_id=f"chat:{uid}:{uuid4().hex}")
    db.add(chat)
    await db.commit()
    return chat


async def messages(db: AsyncSession, uid: int, key: int):
    await owned(db, ChatSession, key, uid)
    rows = await db.scalars(
        select(ChatMessage).where(ChatMessage.session_id == key).order_by(ChatMessage.id)
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "mode": m.mode_used,
            "content": m.content,
            "citations": m.citations,
            "tool_calls": m.tool_calls,
            "created_at": m.created_at,
            "image_url": f"/api/chats/{key}/images/{m.id}" if m.cropped_image_path else None,
        }
        for m in rows
    ]


def image_bytes(value: str) -> bytes:
    try:
        head, body = value.split(",", 1)
        if head != "data:image/png;base64":
            raise ValueError
        raw = base64.b64decode(body, validate=True)
        with Image.open(BytesIO(raw)) as img:
            if img.format != "PNG" or img.width * img.height > 5000000:
                raise ValueError
            img.verify()
        return raw
    except Exception as exc:
        raise HTTPException(422, "截图格式无效或尺寸过大") from exc


async def validate_turn(db: AsyncSession, uid: int, key: int, data: Ask):
    chat = await owned(db, ChatSession, key, uid)
    if (
        data.mode == "rag"
        and chat.scope_limited
        and not (data.folder_id or data.document_id or data.all_library)
    ):
        raise HTTPException(409, "请重新选择检索范围，使用全部资料需要明确选择")
    await require_folder(db, uid, data.folder_id)
    for ident in {data.document_id, data.reading_id} - {None}:
        doc = await owned(db, Document, ident, uid)
        if ident == data.document_id and not doc.is_indexed:
            raise HTTPException(422, "资料未加入索引")
        if ident == data.document_id and doc.parse_status != "ready":
            raise HTTPException(409, "所选资料尚未就绪，请检查索引状态")
    if data.image:
        image_bytes(data.image)
    if key in _busy:
        raise HTTPException(409, "此会话正在回答中")
    return chat


def sse(kind: str, data) -> str:
    return (
        "event: " + kind + "\ndata: " + json.dumps(data, ensure_ascii=False, default=str) + "\n\n"
    )


async def stream(chat: ChatSession, ask: Ask, factory, saver):
    key, uid = chat.id, chat.user_id
    if key in _busy:
        yield sse("error", "此会话正在回答中")
        return
    _busy.add(key)
    stored = None
    turn = None
    try:
        yield sse("status", "正在准备对话")
        from app.ai.study_agent import respond
        from app.ai.tools.base import Turn

        thread = f"{chat.thread_id}:{ask.mode}:{ask.folder_id or 0}:{ask.document_id or 0}"
        turn = Turn(uid, ask, factory, thread, session_id=key)
        answer = []
        async for kind, value in respond(turn, saver):
            if kind == "delta":
                answer.append(value)
            yield sse(kind, value)
        text = "".join(answer).strip()
        if not text:
            raise HTTPException(502, "模型没有返回正文，请稍后重试")
        if ask.image:
            stored = storage.new_path(uid, "chat", "png")
            file = storage.resolve(uid, stored)
            file.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(file.write_bytes, image_bytes(ask.image))
        async with factory() as db:
            record = await owned(db, ChatSession, key, uid, lock=True)
            record.default_mode = ask.mode
            # A general turn does not access or reset the last retrieval scope.
            if ask.mode == "rag":
                record.scope_folder_id = ask.folder_id
                record.scope_document_id = ask.document_id
                record.scope_limited = bool(ask.folder_id or ask.document_id)
            record.updated_at = datetime.now(UTC)
            question = ask.question
            if ask.selection:
                question += "\n\n> " + ask.selection.replace("\n", "\n> ")
            db.add_all(
                [
                    ChatMessage(
                        session_id=key,
                        mode_used=ask.mode,
                        role="user",
                        content=question,
                        cropped_image_path=stored,
                    ),
                    ChatMessage(
                        session_id=key,
                        mode_used=ask.mode,
                        role="assistant",
                        content=text,
                        citations=turn.citations[:10],
                        tool_calls=turn.trace,
                    ),
                ]
            )
            await db.commit()
            stored = None
        yield sse("done", {"id": key})
    except HTTPException as exc:
        if turn and turn.trace:
            yield sse("tools", turn.trace)
        yield sse("error", str(exc.detail))
    except Exception as exc:
        log.error("Study session %s failed (%s)", key, type(exc).__name__)
        if turn and turn.trace:
            yield sse("tools", turn.trace)
        yield sse("error", "伴学服务暂时不可用，请检查模型配置或稍后重试")
    finally:
        _busy.discard(key)
        if stored:
            storage.cleanup(uid, [stored])
