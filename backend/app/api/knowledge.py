from fastapi import APIRouter

from app.api.deps import DB, Current
from app.models import KnowledgePoint
from app.schemas.knowledge import Extract, ImportOutline, Point
from app.services import knowledge
from app.services.owned import owned

router = APIRouter(prefix="/knowledge", tags=["知识点与掌握度"])


@router.get("")
async def tree(db: DB, user: Current):
    return await knowledge.points(db, user.id)


@router.post("", status_code=201)
async def create(db: DB, user: Current, data: Point):
    return {"id": (await knowledge.save(db, user.id, data)).id}


@router.put("/{key}")
async def update(db: DB, user: Current, key: int, data: Point):
    return {"id": (await knowledge.save(db, user.id, data, key)).id}


@router.delete("/{key}", status_code=204)
async def delete(db: DB, user: Current, key: int):
    await db.delete(await owned(db, KnowledgePoint, key, user.id))
    await db.commit()


@router.post("/extract")
async def extract(db: DB, user: Current, data: Extract):
    return await knowledge.extract(db, user.id, data)


@router.post("/import", status_code=201)
async def confirm(db: DB, user: Current, data: ImportOutline):
    return await knowledge.import_outline(db, user.id, data)


@router.post("/{key}/review")
async def review(db: DB, user: Current, key: int):
    return await knowledge.review(db, user.id, key)


@router.post("/{key}/assess")
async def assess(db: DB, user: Current, key: int):
    return await knowledge.assess(db, user.id, key)
