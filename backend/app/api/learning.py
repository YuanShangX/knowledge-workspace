from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DB, Current
from app.schemas.learning import Remember, StageRequest
from app.services import learning

router = APIRouter(prefix="/learning", tags=["学习记忆与水平评价"])


@router.get("/memory")
async def read(db: DB, user: Current, days: Annotated[int, Query(ge=1, le=90)] = 7):
    return await learning.current(db, user.id, days)


@router.post("/memory")
async def write(db: DB, user: Current, data: Remember):
    return await learning.remember(db, user.id, data.text)


@router.post("/evaluate")
async def evaluate(db: DB, user: Current, data: StageRequest):
    return await learning.evaluate(db, user.id, data)


@router.delete("/evaluate", status_code=204)
async def clear(db: DB, user: Current):
    await learning.clear_report(db, user.id)
