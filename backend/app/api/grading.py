import asyncio
from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import DB, Current
from app.models import HomeworkSubmission as Job
from app.schemas.grading import ConfirmGrading, Correction
from app.services import grading, grading_queue, homework_files
from app.services.owned import owned

router = APIRouter(prefix="/grading", tags=["作业批改"])


@router.get("")
async def listing(db: DB, user: Current):
    rows = await db.scalars(select(Job).where(Job.user_id == user.id).order_by(Job.id.desc()))
    return [grading.summary(j) for j in rows]


@router.post("", status_code=202)
async def upload(
    db: DB,
    user: Current,
    files: Annotated[list[UploadFile], File()],
    title: Annotated[str, Form(min_length=1, max_length=255)],
    subject: Annotated[str | None, Form(max_length=128)] = None,
):
    job = await homework_files.upload(db, user.id, title, subject, files)
    grading_queue.notify()
    return grading.summary(job)


@router.get("/{key}")
async def detail(db: DB, user: Current, key: int):
    return await grading.detail(db, user.id, key)


@router.get("/{key}/files/{index}")
async def original(db: DB, user: Current, key: int, index: int):
    job = await owned(db, Job, key, user.id)
    path, file = homework_files.file_at(job, index)
    return FileResponse(path, filename=file["name"])


@router.get("/{key}/files/{index}/{page}")
async def preview(db: DB, user: Current, key: int, index: int, page: int):
    job = await owned(db, Job, key, user.id)
    content = await asyncio.to_thread(homework_files.render, job, index, page)
    return Response(content, media_type="image/png")


@router.post("/{key}/retry", status_code=202)
async def retry(db: DB, user: Current, key: int):
    result = await grading.retry(db, user.id, key)
    grading_queue.notify()
    return result


@router.patch("/{key}/items/{ident}")
async def correct(db: DB, user: Current, key: int, ident: int, data: Correction):
    return await grading.correct(db, user.id, key, ident, data)


@router.post("/{key}/wrong")
async def confirm(db: DB, user: Current, key: int, data: ConfirmGrading):
    return await grading.save_errors(db, user.id, key, data)
