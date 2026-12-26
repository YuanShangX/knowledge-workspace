"""Turn a user-selected source scope into a review without accepting model-supplied IDs."""

from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from app.ai.graphs.review import review
from app.rag.indexer import notify
from app.schemas.library import Mutation
from app.schemas.reading import NoteTitle
from app.schemas.review import Review

from .base import Turn


class GenerateReview(Mutation):
    title: NoteTitle
    kind: Literal["review", "overview"] = "review"
    source: Literal["scope", "reading", "conversation", "library"] = Field(
        description="scope 为已选文档或目录，reading 为当前阅读文档，conversation 仅整理本对话，library 仅适用于明确要求整个资料库。"
    )
    include_chat: bool = Field(default=False, description="仅用户要求时附加本对话的历史内容。")
    focus: str = Field(default="", max_length=1000)


def review_tools(turn: Turn):
    async def generate(db, data: GenerateReview):
        ask = turn.request
        doc_id, folder_id = None, None
        if data.source == "scope":
            doc_id, folder_id = ask.document_id, ask.folder_id
            if not (doc_id or folder_id):
                doc_id = ask.reading_id
            if not (doc_id or folder_id):
                raise HTTPException(422, "请选定文档或目录，或明确要求整理整个资料库")
        elif data.source == "reading":
            doc_id = ask.reading_id
            if not doc_id:
                raise HTTPException(422, "当前未打开阅读文档")
        elif data.source == "library" and (ask.folder_id or ask.document_id):
            raise HTTPException(403, "当前已限制检索范围，请先切换到全部资料")
        use_chat = data.include_chat or data.source == "conversation"
        if use_chat and not turn.session_id:
            raise HTTPException(422, "没有可整理的会话")
        target = folder_id
        if doc_id:
            target = (await turn.check_doc(db, doc_id)).folder_id
        note = await review(
            db,
            turn.uid,
            Review(
                title=data.title,
                kind=data.kind,
                focus=data.focus,
                document_ids=[doc_id] if doc_id else [],
                folder_ids=[folder_id] if folder_id else [],
                all_library=data.source == "library",
                session_id=turn.session_id if use_chat else None,
                target_folder_id=target,
            ),
        )
        await notify()
        return {"id": note.id, "title": note.title}

    return [
        turn.tool(
            "generate_review",
            "用户明确要求生成并保存复习笔记或资料库导读时调用。按范围完整整理、标明来源并自动创建笔记，无需再次创建。",
            GenerateReview,
            generate,
        )
    ]
