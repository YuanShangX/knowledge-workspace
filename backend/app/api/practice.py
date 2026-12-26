from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query

from app.ai.graphs.quiz_graph import quiz
from app.api.deps import DB, Current
from app.rag.indexer import notify
from app.schemas.practice import (
    Generate,
    SubmitPaper,
    SubmitQuestion,
    UpdateWrong,
    WrongFilter,
    WrongSummary,
)
from app.schemas.reading import NoteInfo
from app.services import practice, scoring, wrong_book

router = APIRouter(prefix="/practice", tags=["练习、组卷与错题"])


@router.get("")
async def bank(db: DB, user: Current):
    return await practice.bank(db, user.id)


@router.post("/generate", status_code=201)
async def generate(db: DB, user: Current, data: Generate):
    return await quiz(db, user.id, data)


@router.get("/questions/{key}")
async def question(db: DB, user: Current, key: int):
    pending = scoring.is_grading(user.id, "question", key)
    result = await practice.question(db, user.id, key)
    return {**result, "grading": pending or scoring.is_grading(user.id, "question", key)}


@router.post("/questions/{key}/submit")
async def attempt(db: DB, user: Current, key: int, data: SubmitQuestion):
    return await scoring.submit_question(db, user.id, key, data)


@router.get("/papers/{key}")
async def paper(db: DB, user: Current, key: int):
    pending = scoring.is_grading(user.id, "paper", key)
    result = await practice.detail(db, user.id, key)
    return {
        **result,
        "grading": result["status"] == "draft"
        and (pending or scoring.is_grading(user.id, "paper", key)),
    }


@router.post("/papers/{key}/submit")
async def submit(db: DB, user: Current, key: int, data: SubmitPaper):
    result = await scoring.submit_paper(db, user.id, key, data)
    return {**result, "grading": False}


@router.get("/wrong")
async def wrong(db: DB, user: Current, filters: Annotated[WrongFilter, Query()]):
    return await wrong_book.listing(db, user.id, filters)


@router.patch("/wrong/{key}")
async def change(db: DB, user: Current, key: int, data: UpdateWrong):
    return await wrong_book.update(db, user.id, key, data)


@router.post("/wrong/summarize", status_code=201)
async def summarize(
    db: DB, user: Current, data: WrongSummary, background: BackgroundTasks
) -> NoteInfo:
    background.add_task(notify)
    return await wrong_book.summarize(db, user.id, data)
