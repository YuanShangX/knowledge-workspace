from fastapi import APIRouter
from pydantic import Field, PositiveInt

from app.api.deps import DB, Current
from app.rag.retriever import retrieve
from app.schemas.library import Mutation

router = APIRouter(tags=["混合检索"])


class Search(Mutation):
    query: str = Field(min_length=1, max_length=2000)
    folder_id: PositiveInt | None = None
    document_id: PositiveInt | None = None


@router.post("/search")
async def search(db: DB, user: Current, request: Search):
    return await retrieve(db, user.id, **request.model_dump())
