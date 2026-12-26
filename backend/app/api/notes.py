from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import DB, Current
from app.models import Document, Note, PdfHighlight
from app.rag.indexer import notify
from app.schemas.reading import (
    CreateNote,
    HighlightInfo,
    HighlightInput,
    NoteInfo,
    NoteVersion,
    UpdateNote,
)
from app.services import notes
from app.services.note_pdf import export_pdf
from app.services.owned import owned
from app.services.preview import preview

router = APIRouter(tags=["笔记与阅读"])


@router.get("/notes")
async def list_notes(db: DB, user: Current, folder_id: int | None = None):
    return await notes.list_notes(db, user.id, folder_id)


@router.post("/notes", status_code=201)
async def create(db: DB, user: Current, data: CreateNote, background: BackgroundTasks) -> NoteInfo:
    background.add_task(notify)
    return await notes.create_note(db, user.id, data)


@router.get("/notes/{key}")
async def read(db: DB, user: Current, key: int) -> NoteInfo:
    return await owned(db, Note, key, user.id)


@router.put("/notes/{key}")
async def update(
    db: DB, user: Current, key: int, data: UpdateNote, background: BackgroundTasks
) -> NoteInfo:
    background.add_task(notify)
    return await notes.update_note(db, user.id, key, data)


@router.post(
    "/notes/{key}/pdf",
    responses={200: {"content": {"application/pdf": {}}}},
    response_class=Response,
)
async def download_pdf(db: DB, user: Current, key: int, data: NoteVersion):
    note = await owned(db, Note, key, user.id)
    if note.updated_at != data.expected_updated_at:
        raise HTTPException(409, "笔记版本已变化，请刷新确认后再导出")
    title, content = note.title, note.content_md
    await db.commit()
    return Response(
        await export_pdf(title, content),
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(title + ".pdf", safe="")
        },
    )


@router.get("/documents/{key}/preview")
async def preview_file(db: DB, user: Current, key: int):
    doc = await owned(db, Document, key, user.id)
    path, count = await preview(doc)
    if doc.page_count != count:
        doc.page_count = count
        await db.commit()
    return FileResponse(path, media_type="application/pdf", content_disposition_type="inline")


@router.get("/documents/{key}/highlights")
async def list_marks(db: DB, user: Current, key: int) -> list[HighlightInfo]:
    await owned(db, Document, key, user.id)
    return list(
        await db.scalars(
            select(PdfHighlight)
            .where(PdfHighlight.user_id == user.id, PdfHighlight.document_id == key)
            .order_by(PdfHighlight.page_no, PdfHighlight.id)
        )
    )


@router.post("/documents/{key}/highlights", status_code=201)
async def highlight(db: DB, user: Current, key: int, data: HighlightInput) -> HighlightInfo:
    doc = await owned(db, Document, key, user.id)
    if not doc.page_count or data.page_no > doc.page_count:
        raise HTTPException(422, "标注页码超出文档范围")
    mark = PdfHighlight(user_id=user.id, document_id=key, **data.model_dump(mode="json"))
    db.add(mark)
    await db.commit()
    return mark


@router.delete("/highlights/{key}", status_code=204)
async def remove_mark(db: DB, user: Current, key: int):
    await db.delete(await owned(db, PdfHighlight, key, user.id))
    await db.commit()
