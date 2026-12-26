from pydantic import Field, PositiveInt

from app.models import Note
from app.rag.indexer import notify
from app.rag.retriever import read_document, retrieve
from app.schemas.library import Mutation
from app.schemas.reading import CreateNote, UpdateNote
from app.services import notes
from app.services.owned import owned

from .base import Turn


class Search(Mutation):
    query: str = Field(min_length=1, max_length=1000)


class Read(Mutation):
    document_id: PositiveInt
    page_no: PositiveInt | None = None
    offset: int = Field(default=0, ge=0)


class NoteRef(Mutation):
    note_id: PositiveInt


class Append(NoteRef):
    markdown: str = Field(min_length=1, max_length=40000)


class Empty(Mutation):
    pass


def library_tools(turn: Turn):
    uid = turn.uid
    ask = turn.request

    async def search(db, data):
        rows = await retrieve(
            db, uid, data.query, document_id=ask.document_id, folder_id=ask.folder_id
        )
        turn.cite(rows)
        return rows

    async def read(db, data):
        await turn.check_doc(db, data.document_id)
        rows = await read_document(db, uid, **data.model_dump())
        turn.cite(rows)
        return rows

    async def listing(db, data):
        result = await notes.list_notes(db, uid, ask.folder_id, indexed_only=True)
        return [
            dict(n) for n in result if not ask.document_id or n["document_id"] == ask.document_id
        ][:100]

    async def read_note(db, data):
        note = await owned(db, Note, data.note_id, uid)
        if not note.document_id:
            return "笔记文档已移除"
        await turn.check_doc(db, note.document_id)
        return {"title": note.title, "content_md": note.content_md[:12000]}

    async def create(db, data):
        note = await notes.create_note(db, uid, data)
        await notify()
        return {"id": note.id, "title": note.title}

    async def append(db, data):
        note = await owned(db, Note, data.note_id, uid)
        await turn.check_doc(db, note.document_id)
        saved = await notes.update_note(
            db,
            uid,
            note.id,
            UpdateNote(
                content_md=note.content_md + "\n\n" + data.markdown,
                expected_updated_at=note.updated_at,
            ),
        )
        await notify()
        return {"id": saved.id, "title": saved.title}

    return [
        turn.tool("search_knowledge", "在当前资料范围内补充检索原文与页码。", Search, search),
        turn.tool("read_document", "读取已知文档编号的原文片段，可指定页码。", Read, read),
        turn.tool("list_notes", "列出当前范围的个人笔记。", Empty, listing),
        turn.tool("read_note", "按笔记编号读取内容。", NoteRef, read_note),
        turn.tool(
            "create_note",
            "仅当用户明确要求保存或新建笔记时，写入 Markdown 新笔记。",
            CreateNote,
            create,
            general=True,
        ),
        turn.tool(
            "update_note", "仅在用户明确要求时，将 Markdown 追加至指定笔记。", Append, append
        ),
    ]
