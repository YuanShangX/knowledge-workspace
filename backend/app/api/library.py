from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import TypeAdapter, ValidationError

from app.api.deps import DB, Current
from app.models import Document
from app.rag.indexer import notify
from app.schemas.library import (
    ChangeDocument,
    ChangeFolder,
    FileInfo,
    FolderInfo,
    Library,
    NewFolder,
)
from app.services import library, storage
from app.services.owned import owned

router = APIRouter(tags=["资料库"])


@router.get("/library")
async def tree(db: DB, user: Current, q: Annotated[str, Query(max_length=255)] = "") -> Library:
    return await library.tree(db, user.id, q)


@router.post("/folders", status_code=201)
async def add_folder(db: DB, user: Current, data: NewFolder) -> FolderInfo:
    return await library.create_folder(db, user.id, data)


@router.patch("/folders/{key}")
async def change_folder(db: DB, user: Current, key: int, data: ChangeFolder) -> FolderInfo:
    return await library.change_folder(db, user.id, key, data)


@router.delete("/folders/{key}", status_code=204)
async def delete_folder(db: DB, user: Current, key: int):
    await library.remove(db, user.id, key, folder=True)


@router.post("/documents", status_code=201)
async def upload(
    background: BackgroundTasks,
    db: DB,
    user: Current,
    files: Annotated[list[UploadFile], File()],
    paths: Annotated[str | None, Form()] = None,
    folder_id: Annotated[int | None, Form()] = None,
    is_indexed: Annotated[bool, Form()] = True,
) -> list[FileInfo]:
    try:
        names = (
            TypeAdapter(list[str]).validate_json(paths)
            if paths is not None
            else [f.filename or "" for f in files]
        )
    except ValidationError as exc:
        raise HTTPException(422, "文件路径信息错误") from exc
    background.add_task(notify)
    return await library.upload(db, user.id, files, names, folder_id, is_indexed)


@router.patch("/documents/{key}")
async def change_document(
    db: DB, user: Current, key: int, data: ChangeDocument, background: BackgroundTasks
) -> FileInfo:
    background.add_task(notify)
    return await library.change_document(db, user.id, key, data)


@router.delete("/documents/{key}", status_code=204)
async def delete_document(db: DB, user: Current, key: int):
    await library.remove(db, user.id, key)


@router.get("/documents/{key}/file")
async def file(db: DB, user: Current, key: int):
    doc = await owned(db, Document, key, user.id)
    return FileResponse(storage.existing(user.id, doc.storage_path), filename=doc.file_name)
