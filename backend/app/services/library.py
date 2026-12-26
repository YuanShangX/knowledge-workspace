import asyncio
from pathlib import PurePosixPath

from fastapi import HTTPException, UploadFile
from sqlalchemy import cast, delete, select, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.models import Document, DocumentChunk, Folder, KnowledgePoint, Note
from app.schemas.library import (
    ChangeDocument,
    ChangeFolder,
    FileInfo,
    FolderInfo,
    Library,
    NewFolder,
    clean_name,
)
from app.services import storage
from app.services.owned import lock_library, owned


async def tree(db: AsyncSession, uid: int, search: str = "") -> Library:
    folders = await db.scalars(
        select(Folder).where(Folder.user_id == uid).order_by(Folder.sort_order, Folder.name)
    )
    stmt = (
        select(Document, Note.id)
        .outerjoin(Note, Note.document_id == Document.id)
        .where(Document.user_id == uid)
    )
    if search.strip():
        stmt = stmt.where(Document.file_name.icontains(search.strip(), autoescape=True))
    rows = await db.execute(stmt.order_by(Document.file_name, Document.id))
    return Library(
        folders=[FolderInfo.model_validate(f) for f in folders],
        documents=[
            FileInfo.model_validate(d).model_copy(update={"note_id": nid}) for d, nid in rows
        ],
    )


async def require_folder(db: AsyncSession, uid: int, folder: int | None):
    if folder is not None:
        await owned(db, Folder, folder, uid)


async def create_folder(db: AsyncSession, uid: int, data: NewFolder) -> Folder:
    await lock_library(db, uid)
    await require_folder(db, uid, data.parent_id)
    folder = Folder(user_id=uid, **data.model_dump())
    db.add(folder)
    await db.commit()
    return folder


async def change_folder(db: AsyncSession, uid: int, key: int, data: ChangeFolder) -> Folder:
    await lock_library(db, uid)
    folder = await owned(db, Folder, key, uid)
    if data.name:
        folder.name = data.name
    if "parent_id" in data.model_fields_set:
        if data.parent_id in await descendants(db, uid, key):
            raise HTTPException(409, "无法移动到自身或下级目录")
        await require_folder(db, uid, data.parent_id)
        folder.parent_id = data.parent_id
    await db.commit()
    return folder


async def descendants(db: AsyncSession, uid: int, folder: int) -> set[int]:
    branch = select(Folder.id).where(Folder.user_id == uid, Folder.id == folder).cte(recursive=True)
    branch = branch.union_all(
        select(Folder.id).join(branch, Folder.parent_id == branch.c.id).where(Folder.user_id == uid)
    )
    return set(await db.scalars(select(branch.c.id)))


async def available_name(
    db: AsyncSession,
    uid: int,
    folder: int | None,
    name: str,
    *,
    exclude: int | None = None,
    resolve: bool = True,
) -> str:
    stmt = select(Document.file_name).where(
        Document.user_id == uid, Document.folder_id == folder, Document.id != exclude
    )
    names = set(await db.scalars(stmt))
    if name not in names:
        return name
    if not resolve:
        raise HTTPException(409, "目标目录中已有同名文件")
    stem, ext = name.rsplit(".", 1)
    i = 2
    while True:
        suffix = f" ({i}).{ext}"
        new = stem[: 255 - len(suffix)] + suffix
        if new not in names:
            return new
        i += 1


def segments(filename: str, relative: str) -> list[str]:
    try:
        parts = [clean_name(p) for p in relative.split("/")]
        if len(parts) > 64 or parts[-1] != clean_name(filename):
            raise ValueError
    except ValueError as exc:
        raise HTTPException(422, "上传路径无效，请检查文件名和目录层级") from exc
    if PurePosixPath(parts[-1]).suffix.lower() not in {".md", ".pdf", ".docx"}:
        raise HTTPException(415, "仅支持 PDF、DOCX 和 Markdown 文件")
    return parts


async def upload(
    db: AsyncSession,
    uid: int,
    files: list[UploadFile],
    paths: list[str],
    folder: int | None,
    indexed: bool,
) -> list[Document]:
    if not files or len(paths) != len(files):
        raise HTTPException(422, "文件与目录信息不匹配")
    parts = [segments(f.filename or "", p) for f, p in zip(files, paths, strict=True)]
    await require_folder(db, uid, folder)
    remaining = settings().batch_limit_mb * 1024**2
    stored = []
    docs = []
    try:
        for file, parts_for_file in zip(files, parts, strict=True):
            name = parts_for_file[-1]
            kind = PurePosixPath(name).suffix[1:].lower()
            relative = storage.new_path(uid, "documents", kind)
            stored.append(relative)
            size = await asyncio.to_thread(
                storage.write_upload, uid, relative, file.file, remaining
            )
            remaining -= size
            pages = await asyncio.to_thread(
                storage.inspect_document, storage.resolve(uid, relative), kind
            )
            docs.append(
                Document(
                    user_id=uid,
                    file_name=name,
                    file_type=kind,
                    file_size=size,
                    storage_path=relative,
                    page_count=pages,
                    is_indexed=indexed,
                )
            )
        await lock_library(db, uid)
        await require_folder(db, uid, folder)
        by_path = {
            (f.parent_id, f.name): f.id
            for f in await db.scalars(select(Folder).where(Folder.user_id == uid))
        }
        for doc, path in zip(docs, parts, strict=True):
            parent = folder
            for segment in path[:-1]:
                if (parent, segment) not in by_path:
                    node = Folder(user_id=uid, name=segment, parent_id=parent)
                    db.add(node)
                    await db.flush()
                    by_path[parent, segment] = node.id
                parent = by_path[parent, segment]
            doc.folder_id = parent
            doc.file_name = await available_name(db, uid, parent, doc.file_name)
            db.add(doc)
        await db.commit()
    except BaseException:
        await db.rollback()
        await asyncio.to_thread(storage.cleanup, uid, stored)
        raise
    return docs


async def change_document(db: AsyncSession, uid: int, key: int, data: ChangeDocument) -> Document:
    await lock_library(db, uid)
    doc = await owned(db, Document, key, uid, lock=True)
    if "folder_id" in data.model_fields_set:
        await require_folder(db, uid, data.folder_id)
        doc.folder_id = data.folder_id
    if data.file_name or "folder_id" in data.model_fields_set:
        previous_name = doc.file_name
        name = data.file_name or doc.file_name
        if PurePosixPath(name).suffix.lower() != "." + doc.file_type:
            raise HTTPException(422, "请保留原文件扩展名")
        doc.file_name = await available_name(
            db, uid, doc.folder_id, name, exclude=doc.id, resolve=False
        )
        if doc.file_name != previous_name:
            await db.execute(
                update(DocumentChunk)
                .where(DocumentChunk.user_id == uid, DocumentChunk.document_id == doc.id)
                .values(
                    chunk_metadata=DocumentChunk.chunk_metadata.op("||")(
                        cast({"file_name": doc.file_name}, JSONB)
                    )
                )
                .execution_options(synchronize_session=False)
            )
        note = await db.scalar(select(Note).where(Note.user_id == uid, Note.document_id == key))
        if note:
            note.folder_id = doc.folder_id
            note.title = PurePosixPath(doc.file_name).stem
    if data.is_indexed is not None and data.is_indexed != doc.is_indexed or data.retry:
        if data.is_indexed is not None:
            doc.is_indexed = data.is_indexed
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.user_id == uid, DocumentChunk.document_id == key
            )
        )
        doc.parse_status = "uploaded"
        doc.error_msg = None
    await db.commit()
    await db.refresh(doc)
    return doc


async def remove(db: AsyncSession, uid: int, key: int, *, folder: bool = False):
    await lock_library(db, uid)
    if folder:
        root = await owned(db, Folder, key, uid)
        ids = await descendants(db, uid, key)
        docs = list(
            await db.scalars(
                select(Document)
                .where(Document.user_id == uid, Document.folder_id.in_(ids))
                .with_for_update()
            )
        )
    else:
        root = await owned(db, Document, key, uid, lock=True)
        docs = [root]
    doc_ids = {doc.id for doc in docs}
    paths = []
    for doc in docs:
        paths.append(doc.storage_path)
        if doc.file_type == "docx":
            paths.append(doc.storage_path + ".pdf")
        if doc.parsed_md_path:
            paths.append(doc.parsed_md_path)
    if doc_ids:
        # Only remove notes backed by the deleted Markdown file itself.
        await db.execute(
            delete(Note).where(
                Note.user_id == uid,
                Note.document_id.in_(doc_ids),
                Note.folder_id.is_not_distinct_from(
                    select(Document.folder_id)
                    .where(Document.id == Note.document_id)
                    .scalar_subquery()
                ),
            )
        )
        for point in await db.scalars(
            select(KnowledgePoint).where(KnowledgePoint.user_id == uid).with_for_update()
        ):
            point.related_doc_ids = [i for i in point.related_doc_ids if i not in doc_ids]
    await db.delete(root)
    await db.commit()
    await asyncio.to_thread(storage.cleanup, uid, paths)
