from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DB, Current
from app.schemas.exams import ExamFilter, SchoolFilter
from app.services import exams

router = APIRouter(prefix="/exams", tags=["考试与院校信息"])


@router.get("")
async def schedules(db: DB, user: Current, filters: Annotated[ExamFilter, Query()]):
    return await exams.exams(db, filters)


@router.get("/schools")
async def school_programs(db: DB, user: Current, filters: Annotated[SchoolFilter, Query()]):
    return await exams.schools(db, filters)
