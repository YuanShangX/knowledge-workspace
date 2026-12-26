"""Opt-in real-time check. No simulated timestamps, no requests during the countdown."""

import asyncio
import os
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.session import create_engine
from app.models import FocusSession, User
from app.schemas.planning import StartFocus
from app.services import focus, timer_worker


@pytest.mark.skipif(os.environ.get("KW_REAL_TIMER") != "1", reason="需显式运行 25 分钟真实计时测试")
@pytest.mark.asyncio
async def test_real_timer_without_browser(test_settings, migrations, monkeypatch):
    assert test_settings.db_name.startswith("kw_test_")
    engine = create_engine(test_settings)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(timer_worker, "session_factory", lambda: factory)
    try:
        async with factory() as db:
            account = User(username="timer_25min", password_hash="test-only")
            db.add(account)
            await db.flush()
            uid = account.id
            first = await focus.start(db, uid, StartFocus(planned_minutes=25))
        print("Timer started", first["started_at"], flush=True)
        async with timer_worker.timers():
            await asyncio.sleep(25 * 60 + 5)
            async with factory() as db:
                row = await db.scalar(select(FocusSession).where(FocusSession.id == first["id"]))
                assert row.status == "completed" and row.actual_seconds == 1500
                assert row.ended_at - row.started_at == timedelta(minutes=25)
                print("Closed by worker", row.ended_at, flush=True)
                await db.delete(await db.get(User, uid))
                await db.commit()
    finally:
        await engine.dispose()
