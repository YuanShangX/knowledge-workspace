from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request

from app.ai.graphs.review import review
from app.api.deps import DB, Current
from app.rag.indexer import notify
from app.schemas.reading import NoteInfo
from app.schemas.review import Review, ReviewJob

router = APIRouter(prefix="/reviews", tags=["复习资料"])


@router.post("", status_code=201)
async def generate(db: DB, user: Current, data: Review, background: BackgroundTasks) -> NoteInfo:
    background.add_task(notify)
    return await review(db, user.id, data)


@router.post("/jobs", status_code=202)
async def start_job(user: Current, data: Review, request: Request) -> ReviewJob:
    return request.app.state.review_jobs.start(user.id, data)


@router.get("/jobs/current")
async def current_job(user: Current, request: Request) -> ReviewJob | None:
    return request.app.state.review_jobs.current(user.id)


@router.post("/jobs/{key}/cancel")
async def cancel_job(user: Current, key: UUID, request: Request) -> ReviewJob:
    return await request.app.state.review_jobs.cancel(user.id, key)
