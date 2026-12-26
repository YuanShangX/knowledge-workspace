"""One background consumer in the single-process desktop deployment."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import HTTPException
from sqlalchemy import select, update

from app.ai.graphs import grading_graph
from app.core.session import session_factory
from app.models import HomeworkSubmission as Job
from app.services.owned import owned

log = logging.getLogger(__name__)
_signal: asyncio.Event | None = None


def notify():
    if _signal is not None:
        _signal.set()


async def claim(factory):
    async with factory() as db:
        job = await db.scalar(
            select(Job)
            .where(Job.status == "pending")
            .order_by(Job.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job:
            job.status = "grading"
            # PostgreSQL recomputes the generated thread id on UPDATE. Load it before detaching.
            await db.flush()
            await db.refresh(job)
            await db.commit()
        return job


async def process(factory, job: Job, saver):
    try:
        await grading_graph.run(factory, job, saver)
    except Exception as exc:
        log.warning("Homework %d failed (%s)", job.id, type(exc).__name__)
        async with factory() as db:
            item = await owned(db, Job, job.id, job.user_id, lock=True)
            if item.status == "grading":
                item.status = "failed"
                item.overall_comment = (
                    str(exc.detail)
                    if isinstance(exc, HTTPException)
                    else "批改未完成，请检查图片和视觉模型配置后重试"
                )
                if not item.total_questions:
                    item.processed_pages = 0
                await db.commit()


async def consume(signal: asyncio.Event, saver):
    factory = session_factory()
    while True:
        try:
            signal.clear()
            job = await claim(factory)
            if job:
                await process(factory, job, saver)
                continue
            with suppress(TimeoutError):
                await asyncio.wait_for(signal.wait(), timeout=10)
        except Exception:
            log.exception("Grading queue unavailable")
            await asyncio.sleep(5)


@asynccontextmanager
async def grading_worker(saver):
    global _signal
    async with session_factory()() as db:
        await db.execute(update(Job).where(Job.status == "grading").values(status="pending"))
        await db.commit()
    _signal = asyncio.Event()
    task = asyncio.create_task(consume(_signal, saver))
    try:
        yield
    finally:
        _signal = None
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
