"""Close expired timers even when the student's browser is closed."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.session import session_factory
from app.models import FocusSession
from app.services.focus import deadline

log = logging.getLogger(__name__)


async def expire(factory):
    now = datetime.now(UTC)
    wait = 60.0
    async with factory() as db:
        rows = await db.scalars(
            select(FocusSession)
            .where(FocusSession.status == "running")
            .with_for_update(skip_locked=True)
        )
        for row in rows:
            end = deadline(row)
            if end <= now:
                row.ended_at = end
                row.actual_seconds = row.planned_minutes * 60
                row.status = "completed"
            else:
                wait = min(wait, (end - now).total_seconds())
        await db.commit()
    return wait


async def run():
    factory = session_factory()
    while True:
        try:
            wait = await expire(factory)
        except Exception:
            log.exception("Timer settlement failed")
            wait = 10
        await asyncio.sleep(max(0.1, wait))


@asynccontextmanager
async def timers():
    task = asyncio.create_task(run())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
