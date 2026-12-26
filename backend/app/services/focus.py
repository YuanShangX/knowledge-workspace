"""Server time owns timers. Cross-midnight durations are clipped to each calendar window."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import midnight, today
from app.core.settings import settings
from app.models import FocusSession as Session
from app.models import StudyPlan, StudyTask
from app.schemas.planning import StartFocus
from app.services import tasks
from app.services.owned import lock_library, owned


def deadline(row: Session):
    return row.started_at + timedelta(minutes=row.planned_minutes)


def view(row: Session):
    return {
        "id": row.id,
        "task_id": row.task_id,
        "planned_minutes": row.planned_minutes,
        "actual_seconds": row.actual_seconds,
        "started_at": row.started_at,
        "ends_at": deadline(row),
        "ended_at": row.ended_at,
        "status": row.status,
    }


async def settle(db: AsyncSession, uid: int, *, now: datetime | None = None):
    row = await db.scalar(
        select(Session).where(Session.user_id == uid, Session.status == "running").with_for_update()
    )
    current = now or datetime.now(UTC)
    if row and current >= deadline(row):
        row.ended_at = deadline(row)
        row.actual_seconds = row.planned_minutes * 60
        row.status = "completed"
        await db.flush()
        return None
    return row


async def start(db: AsyncSession, uid: int, data: StartFocus):
    await lock_library(db, uid)
    if await settle(db, uid):
        raise HTTPException(409, "已有进行中的番茄钟，请先完成或结束本次专注")
    if data.task_id:
        task = await owned(db, StudyTask, data.task_id, uid, lock=True)
        if task.status == "done":
            raise HTTPException(409, "该待办已经完成，请选择未完成的任务")
        if task.plan_id and (await owned(db, StudyPlan, task.plan_id, uid)).status != "active":
            raise HTTPException(409, "此计划已归档")
        task.status = "in_progress"
    row = Session(user_id=uid, started_at=datetime.now(UTC), **data.model_dump())
    db.add(row)
    await db.commit()
    return view(row)


async def stop(db: AsyncSession, uid: int, key: int):
    row = await owned(db, Session, key, uid, lock=True)
    if row.status == "running":
        now = max(datetime.now(UTC), row.started_at)
        row.ended_at = min(now, deadline(row))
        row.actual_seconds = int((row.ended_at - row.started_at).total_seconds())
        row.status = "completed" if now >= deadline(row) else "aborted"
        await db.commit()
    return view(row)


async def status(db: AsyncSession, uid: int):
    now = datetime.now(UTC)
    row = await settle(db, uid, now=now)
    await db.commit()
    return {
        "server_time": now,
        "today": today(),
        "timezone": settings().study_timezone,
        "running": view(row) if row else None,
    }


async def totals(db: AsyncSession, uid: int, start, end, now, rows):
    left, right = midnight(start), midnight(end + timedelta(days=1))
    seconds = completed = 0
    for row in rows:
        until = min(row.ended_at or now, deadline(row))
        seconds += max(0, int((min(until, right) - max(row.started_at, left)).total_seconds()))
        completed += int(row.status == "completed" and left <= row.ended_at < right)
    return {
        "seconds": seconds,
        "completed": completed,
        "tasks": await tasks.stats(db, uid, start, end),
    }


async def record(db: AsyncSession, uid: int):
    state = await status(db, uid)
    day = state["today"]
    week = day - timedelta(days=day.weekday())
    rows = list(
        await db.scalars(
            select(Session)
            .where(
                Session.user_id == uid,
                (Session.ended_at >= midnight(week)) | Session.ended_at.is_(None),
            )
            .order_by(Session.started_at.desc())
        )
    )
    return {
        **state,
        "day": await totals(db, uid, day, day, state["server_time"], rows),
        "week": await totals(db, uid, week, week + timedelta(days=6), state["server_time"], rows),
        "sessions": [view(row) for row in rows],
    }
