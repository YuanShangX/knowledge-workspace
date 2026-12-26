from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import KnowledgePoint
from app.models import StudyPlan as Plan
from app.models import StudyTask as Task
from app.schemas.planning import EditTask, NewTask, TaskFilter
from app.services.owned import lock_library, owned


def view(t: Task):
    return {
        field: getattr(t, field)
        for field in (
            "id",
            "title",
            "scheduled_date",
            "estimated_minutes",
            "status",
            "created_by",
            "plan_id",
            "knowledge_point_id",
            "completed_at",
            "created_at",
        )
    }


def current(uid: int):
    # On plan revisions, completed work still counts in the student's record.
    return (
        select(Task)
        .outerjoin(Plan, Plan.id == Task.plan_id)
        .where(
            Task.user_id == uid,
            or_(Task.plan_id.is_(None), Plan.status == "active", Task.status == "done"),
        )
    )


async def listing(db: AsyncSession, uid: int, filters: TaskFilter):
    if filters.plan_id:
        await owned(db, Plan, filters.plan_id, uid)
        query = select(Task).where(Task.user_id == uid, Task.plan_id == filters.plan_id)
    else:
        query = current(uid)
    if filters.start:
        query = query.where(Task.scheduled_date >= filters.start)
    if filters.end:
        query = query.where(Task.scheduled_date <= filters.end)
    if filters.status:
        query = query.where(Task.status == filters.status)
    return [view(task) for task in await db.scalars(query.order_by(Task.scheduled_date, Task.id))]


async def stats(db: AsyncSession, uid: int, start: date | None, end: date):
    stmt = current(uid).where(Task.scheduled_date <= end)
    if start:
        stmt = stmt.where(Task.scheduled_date >= start)
    total, done = (
        await db.execute(
            stmt.with_only_columns(
                func.count(Task.id), func.count(Task.id).filter(Task.status == "done")
            )
        )
    ).one()
    return {"total": total, "done": done, "rate": round(done * 100 / total, 2) if total else None}


async def recalculate(db: AsyncSession, uid: int, plan_id: int | None):
    if not plan_id:
        return
    plan = await owned(db, Plan, plan_id, uid, lock=True)
    if plan.status != "active":
        raise HTTPException(409, "已归档计划中的任务只供回顾")
    await db.flush()
    total, done = (
        await db.execute(
            select(func.count(Task.id), func.count(Task.id).filter(Task.status == "done")).where(
                Task.user_id == uid, Task.plan_id == plan.id
            )
        )
    ).one()
    plan.completion_rate = (
        (Decimal(done) * 100 / total).quantize(Decimal(".01")) if total else Decimal(0)
    )


async def create(db: AsyncSession, uid: int, data: NewTask, *, by="user"):
    await lock_library(db, uid)
    if data.knowledge_point_id:
        await owned(db, KnowledgePoint, data.knowledge_point_id, uid)
    task = Task(user_id=uid, created_by=by, **data.model_dump())
    db.add(task)
    await db.commit()
    return view(task)


async def edit(db: AsyncSession, uid: int, key: int, data: EditTask):
    await lock_library(db, uid)
    task = await owned(db, Task, key, uid, lock=True)
    if data.knowledge_point_id:
        await owned(db, KnowledgePoint, data.knowledge_point_id, uid)
    if data.scheduled_date and task.plan_id:
        plan = await owned(db, Plan, task.plan_id, uid)
        if not plan.start_date <= data.scheduled_date <= plan.end_date:
            raise HTTPException(422, "请将计划任务安排在对应的计划日期内")
    if data.status and data.status != task.status:
        task.completed_at = datetime.now(UTC) if data.status == "done" else None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    await recalculate(db, uid, task.plan_id)
    await db.commit()
    return view(task)


async def remove(db: AsyncSession, uid: int, key: int):
    from app.services.focus import settle

    await lock_library(db, uid)
    task = await owned(db, Task, key, uid, lock=True)
    running = await settle(db, uid)
    if running and running.task_id == key:
        raise HTTPException(409, "请先结束与这项任务关联的专注")
    await db.delete(task)
    await recalculate(db, uid, task.plan_id)
    await db.commit()
