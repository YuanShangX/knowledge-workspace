"""Markdown notes and versioned backing files share one write path with AI tools."""

import asyncio
from pathlib import PurePosixPath

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentChunk, Note
from app.schemas.reading import CreateNote, UpdateNote
from app.services import library, storage
from app.services.owned import lock_library, owned


async def list_notes(
    db: AsyncSession, uid: int, folder_id: int | None = None, *, indexed_only: bool = False
):
    stmt = select(
        Note.id, Note.folder_id, Note.title, Note.note_type, Note.document_id, Note.updated_at
    ).where(Note.user_id == uid)
    if indexed_only:
        stmt = stmt.join(Document, Document.id == Note.document_id).where(
            Document.user_id == uid, Document.is_indexed.is_(True)
        )
    if folder_id is not None:
        await library.require_folder(db, uid, folder_id)
        stmt = stmt.where(Note.folder_id.in_(await library.descendants(db, uid, folder_id)))
    return (await db.execute(stmt.order_by(Note.updated_at.desc()))).mappings().all()


async def create_note(db: AsyncSession, uid: int, data: CreateNote, kind: str = "general") -> Note:
    await lock_library(db, uid)
    await library.require_folder(db, uid, data.folder_id)
    stem = data.title[:-3] if data.title.lower().endswith(".md") else data.title
    filename = await library.available_name(db, uid, data.folder_id, stem + ".md")
    doc = Document(
        user_id=uid,
        folder_id=data.folder_id,
        file_name=filename,
        file_type="md",
        file_size=0,
        storage_path="",
        is_indexed=True,
    )
    note = Note(
        user_id=uid,
        folder_id=data.folder_id,
        title=PurePosixPath(filename).stem,
        content_md=data.content_md,
        note_type=kind,
    )
    return await persist(db, note, doc)


async def update_note(db: AsyncSession, uid: int, key: int, data: UpdateNote) -> Note:
    await lock_library(db, uid)
    note = await owned(db, Note, key, uid, lock=True)
    if note.updated_at != data.expected_updated_at:
        raise HTTPException(409, "笔记已在其他窗口更新，请复制当前内容后刷新")
    if not note.document_id:
        raise HTTPException(409, "笔记关联文档已移除")
    doc = await owned(db, Document, note.document_id, uid, lock=True)
    if note.content_md == data.content_md:
        return note
    note.content_md = data.content_md
    return await persist(db, note, doc)


async def persist(db: AsyncSession, note: Note, doc: Document) -> Note:
    uid = note.user_id
    previous = [path for path in (doc.storage_path, doc.parsed_md_path) if path]
    relative = storage.new_path(uid, "notes", "md")
    target = storage.resolve(uid, relative)
    target.parent.mkdir(exist_ok=True, parents=True)
    try:
        doc.file_size = await asyncio.to_thread(target.write_bytes, note.content_md.encode())
        doc.storage_path = relative
        doc.parse_status = "uploaded"
        doc.error_msg = None
        doc.parsed_md_path = None
        db.add(doc)
        await db.flush()
        if previous:
            await db.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.user_id == uid, DocumentChunk.document_id == doc.id
                )
            )
        note.document_id = doc.id
        db.add(note)
        await db.commit()
    except BaseException:
        await db.rollback()
        await asyncio.to_thread(storage.cleanup, uid, [relative])
        raise
    await asyncio.to_thread(storage.cleanup, uid, previous)
    await db.refresh(note)
    return note
