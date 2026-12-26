import re
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import StudyPlan, StudyTask
from app.schemas.planning import BuildPlan, GeneratedPlan, TaskFilter
from app.services import focus, tasks
from app.services.owned import lock_library, owned


def view(row: StudyPlan, *, full=False):
    data = {
        "id": row.id,
        "title": row.title,
        "plan_scope": row.plan_scope,
        "start_date": row.start_date,
        "end_date": row.end_date,
        "completion_rate": float(row.completion_rate),
        "status": row.status,
        "created_at": row.created_at,
    }
    if full:
        data.update(content_md=row.content_md, input_snapshot=row.input_snapshot)
    return data


async def listing(db: AsyncSession, uid: int):
    return [
        view(p)
        for p in await db.scalars(
            select(StudyPlan).where(StudyPlan.user_id == uid).order_by(StudyPlan.id.desc())
        )
    ]


async def detail(db: AsyncSession, uid: int, key: int):
    plan = await owned(db, StudyPlan, key, uid)
    return {**view(plan, full=True), "tasks": await tasks.listing(db, uid, TaskFilter(plan_id=key))}


async def change_status(db: AsyncSession, uid: int, key: int):
    await lock_library(db, uid)
    row = await owned(db, StudyPlan, key, uid, lock=True)
    await can_replace(db, uid, row)
    row.status = "archived"
    await db.commit()
    return view(row)


async def can_replace(db: AsyncSession, uid: int, row: StudyPlan):
    if row.status != "active":
        raise HTTPException(409, "计划已归档，不能重复调整")
    timer = await focus.settle(db, uid)
    if (
        timer
        and timer.task_id
        and (await owned(db, StudyTask, timer.task_id, uid)).plan_id == row.id
    ):
        raise HTTPException(409, "此计划有正在专注的任务，请专注结束后再调整")


async def commitments(db: AsyncSession, uid: int, data: BuildPlan):
    query = (
        tasks.current(uid)
        .where(StudyTask.scheduled_date.between(data.start_date, data.end_date))
        .order_by(StudyTask.id)
    )
    return [
        {
            "id": t.id,
            "title": t.title,
            "date": t.scheduled_date.isoformat(),
            "minutes": t.estimated_minutes,
            "status": t.status,
            "replace": bool(
                data.replace_plan_id and t.plan_id == data.replace_plan_id and t.status != "done"
            ),
        }
        for t in await db.scalars(query)
    ]


def capacities(data: BuildPlan, minutes: int, booked: list[dict]):
    available = {}
    for i in range((data.end_date - data.start_date).days + 1):
        day = (data.start_date + timedelta(days=i)).isoformat()
        reserved = sum(t["minutes"] or 0 for t in booked if t["date"] == day and not t["replace"])
        available[day] = max(0, minutes - reserved)
    return available


async def save(db: AsyncSession, uid: int, data: BuildPlan, snapshot: dict, output: GeneratedPlan):
    await lock_library(db, uid)
    if await commitments(db, uid, data) != snapshot["commitments"]:
        raise HTTPException(409, "生成期间待办发生变化，请重新生成以避免重复安排")
    if data.replace_plan_id:
        old = await owned(db, StudyPlan, data.replace_plan_id, uid, lock=True)
        await can_replace(db, uid, old)
        old.status = "archived"
    content = output.content_md.strip()
    heading, _, rest = content.partition("\n")
    if heading.strip() == "# " + data.title and rest.strip():
        content = rest.strip()
    plan = StudyPlan(
        user_id=uid,
        title=data.title,
        plan_scope=data.plan_scope,
        start_date=data.start_date,
        end_date=data.end_date,
        input_snapshot=snapshot,
        content_md=re.sub(r"^# +", "## ", content, flags=re.MULTILINE),
    )
    db.add(plan)
    await db.flush()
    db.add_all(
        [
            StudyTask(user_id=uid, created_by="plan", plan_id=plan.id, **t.model_dump())
            for t in output.tasks
        ]
    )
    await db.commit()
    return {**view(plan), "task_count": len(output.tasks)}
