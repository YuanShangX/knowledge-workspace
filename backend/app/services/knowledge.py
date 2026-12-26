from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm import complete, structured
from app.models import Document, WrongQuestion
from app.models import KnowledgePoint as KP
from app.models import UserKnowledgeState as State
from app.schemas.knowledge import Extract, ImportOutline, Outline, Point
from app.services import library, sources
from app.services.owned import lock_library, owned


async def points(db: AsyncSession, uid: int) -> list[dict]:
    records = await db.execute(
        select(KP, State)
        .outerjoin(State, State.knowledge_point_id == KP.id)
        .where(KP.user_id == uid)
        .order_by(KP.id)
    )
    return [
        {
            "id": p.id,
            "name": p.name,
            "subject": p.subject,
            "description": p.description,
            "parent_id": p.parent_id,
            "folder_id": p.folder_id,
            "related_doc_ids": p.related_doc_ids,
            "mastery_score": float(s.mastery_score) if s and s.practice_count else None,
            "practice_count": s.practice_count if s else 0,
            "wrong_count": s.wrong_count if s else 0,
            "last_studied_at": s.last_studied_at if s else None,
            "last_reviewed_at": s.last_reviewed_at if s else None,
            "ai_evaluation": s.ai_evaluation if s else None,
        }
        for p, s in records
    ]


async def validate(db: AsyncSession, uid: int, data: Point, key: int | None = None):
    await library.require_folder(db, uid, data.folder_id)
    if data.parent_id:
        await owned(db, KP, data.parent_id, uid)
    if data.related_doc_ids:
        ids = set(
            await db.scalars(
                select(Document.id).where(
                    Document.user_id == uid, Document.id.in_(data.related_doc_ids)
                )
            )
        )
        if set(data.related_doc_ids) != ids:
            raise HTTPException(404, "关联资料不存在")
    if key:
        parents = dict(
            (await db.execute(select(KP.id, KP.parent_id).where(KP.user_id == uid))).all()
        )
        cur = data.parent_id
        while cur:
            if cur == key:
                raise HTTPException(409, "不能把知识点移动到自身或下级")
            cur = parents.get(cur)
    if await db.scalar(
        select(KP.id).where(
            KP.user_id == uid,
            KP.parent_id == data.parent_id,
            KP.subject == data.subject,
            KP.name == data.name,
            KP.id != key,
        )
    ):
        raise HTTPException(409, "该学科同级已存在同名知识点")


async def save(
    db: AsyncSession, uid: int, data: Point, key: int | None = None, *, commit=True
) -> KP:
    await lock_library(db, uid)
    await validate(db, uid, data, key)
    point = await owned(db, KP, key, uid) if key else KP(user_id=uid)
    for field, val in data.model_dump().items():
        setattr(point, field, val)
    point.related_doc_ids = list(dict.fromkeys(data.related_doc_ids))
    db.add(point)
    await db.flush()
    if not key:
        db.add(State(user_id=uid, knowledge_point_id=point.id))
    if commit:
        await db.commit()
    return point


async def state_for(db: AsyncSession, uid: int, key: int) -> State:
    await owned(db, KP, key, uid, lock=True)
    state = await db.scalar(
        select(State).where(State.user_id == uid, State.knowledge_point_id == key).with_for_update()
    )
    if state is None:
        state = State(user_id=uid, knowledge_point_id=key)
        db.add(state)
        await db.flush()
    return state


async def record(db: AsyncSession, uid: int, key: int | None, ratio: float):
    if key is None:
        return
    if not 0 <= ratio <= 1:
        raise ValueError("得分比例越界")
    state = await state_for(db, uid, key)
    current = Decimal(str(ratio)) * 100
    weighted = (
        current
        if not state.practice_count
        else state.mastery_score * Decimal(".7") + current * Decimal(".3")
    )
    state.mastery_score = weighted.quantize(Decimal(".01"))
    state.practice_count += 1
    state.wrong_count += int(ratio < 1)
    state.last_studied_at = datetime.now(UTC)
    state.ai_evaluation = None


async def review(db: AsyncSession, uid: int, key: int):
    state = await state_for(db, uid, key)
    state.last_reviewed_at = datetime.now(UTC)
    await db.commit()
    return {"reviewed_at": state.last_reviewed_at}


async def assess(db: AsyncSession, uid: int, key: int):
    await owned(db, KP, key, uid)
    point = next(p for p in await points(db, uid) if p["id"] == key)
    if not point["practice_count"]:
        raise HTTPException(422, "还没有作答记录，请练习后再分析")
    errors = list(
        await db.scalars(
            select(WrongQuestion.error_type)
            .where(WrongQuestion.user_id == uid, WrongQuestion.knowledge_point_id == key)
            .order_by(WrongQuestion.last_wrong_at.desc())
            .limit(12)
        )
    )
    await db.commit()
    summary = await complete(
        f"根据知识点的真实统计和近期错误分类，给出一段 150 字以内的中文薄弱点简评和可操作练习建议。样本不足请明确说明，不推测未知信息。{point}，错误类型 {errors}"
    )
    state = await state_for(db, uid, key)
    if state.practice_count != point["practice_count"]:
        raise HTTPException(409, "作答记录已更新，请重新分析")
    state.ai_evaluation = summary
    await db.commit()
    return {"summary": summary}


async def extract(db: AsyncSession, uid: int, data: Extract) -> Outline:
    docs = await sources.selected(db, uid, data)
    versions = sources.versions(docs)
    if not docs:
        raise HTTPException(422, "请先选择已就绪的资料")
    hits = await sources.passages(db, uid, docs, data.subject, limit_per_doc=10)
    text, included = sources.evidence(hits, 25000, numbered=True)
    await db.commit()
    outline = await structured(
        "为学科「"
        + data.subject
        + "」按正文抽取层级知识点，父项排在子项前，顶层 parent_name 为 null，名称唯一，不超过 12 项。每项只关联引用到的真实文档编号。资料如下："
        + text,
        Outline,
    )
    verify_outline(outline, included)
    await sources.confirm_versions(db, uid, versions)
    return outline


def verify_outline(data: Outline, ids: set[int] | None = None):
    seen = set()
    for item in data.topics:
        if item.name in seen or item.parent_name and item.parent_name not in seen:
            raise HTTPException(422, "知识点关系重复或父项缺失，请检查大纲")
        if ids is not None and not set(item.document_ids) <= ids:
            raise HTTPException(502, "模型返回了无效文档编号，请重新提取")
        seen.add(item.name)


async def import_outline(db: AsyncSession, uid: int, data: ImportOutline):
    verify_outline(data)
    mapping = {}
    for row in data.topics:
        item = Point(
            name=row.name,
            subject=data.subject,
            description=row.description,
            folder_id=data.folder_id,
            parent_id=mapping.get(row.parent_name, data.parent_id),
            related_doc_ids=row.document_ids,
        )
        mapping[row.name] = (await save(db, uid, item, commit=False)).id
    await db.commit()
    return {"ids": list(mapping.values())}
