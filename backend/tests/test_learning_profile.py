from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.ai.study_agent import load_profile
from app.ai.tools.base import Turn
from app.core.dates import midnight, today
from app.main import app
from app.models import FocusSession, UserProfile, WrongQuestion
from app.schemas.chat import Ask
from app.schemas.learning import Evaluation
from app.services import learning
from tests.test_library_api import signup
from tests.test_practice_api import JUDGE, SINGLE, create

pytestmark = pytest.mark.asyncio


async def test_explicit_editable_memory_and_account_isolation(client):
    assert (await client.get("/learning/memory")).status_code == 401
    uid = await signup(client)
    assert (await client.post("/learning/memory", json={"text": "   "})).status_code == 422
    assert (await client.put("/auth/profile", json={"answer_detail": "invalid"})).status_code == 422
    assert (await client.put("/auth/profile", json={"stage_report": {}})).status_code == 422
    note = "讲概率时先画树状图"
    assert (await client.post("/learning/memory", json={"text": note})).json()["changed"]
    assert not (await client.post("/learning/memory", json={"text": note})).json()["changed"]
    assert (await client.post("/learning/memory", json={"text": "数" * 1800})).status_code == 422
    await client.put("/auth/profile", json={"answer_detail": "详细", "target_exam_type": "考研"})
    turn = Turn(
        uid, Ask(mode="general", question="条件概率"), app.state.test_factory, "fresh-thread"
    )
    await load_profile(turn)
    assert turn.profile["agent_memory_notes"] == note and turn.profile["answer_detail"] == "详细"
    assert "stage_report" not in turn.profile
    assert (await client.get("/learning/memory?days=0")).status_code == 422
    assert (await client.post("/learning/evaluate", json={"days": 90})).status_code == 422
    assert (await client.post("/learning/evaluate", json={"days": 42})).status_code == 422
    await signup(client, "other")
    assert (await client.get("/auth/me")).json()["profile"]["agent_memory_notes"] is None
    await client.post("/auth/login", json={"username": "tester", "password": "test-password"})
    await client.put("/auth/profile", json={"agent_memory_notes": None})
    await load_profile(turn)
    assert not turn.profile["agent_memory_notes"] and turn.profile["target_exam_type"] == "考研"


async def test_real_metrics_and_cross_day_focus(client):
    _, paper, ids = await create(client, [SINGLE, JUDGE], paper=True)
    uid = (await client.get("/auth/me")).json()["id"]
    await client.post("/knowledge", json={"name": "未测知识点"})
    assert (await client.post("/learning/evaluate", json={})).status_code == 422
    await client.post(
        f"/practice/papers/{paper}/submit", json={"answers": {ids[0]: "B", ids[1]: "正确"}}
    )
    first = midnight(today() - timedelta(days=6))
    async with app.state.test_factory.begin() as db:
        db.add(
            FocusSession(
                user_id=uid,
                planned_minutes=25,
                status="completed",
                started_at=first - timedelta(minutes=15),
                ended_at=first + timedelta(minutes=10),
                actual_seconds=1500,
            )
        )
        for i in range(24):
            db.add(
                WrongQuestion(
                    user_id=uid,
                    question_snapshot={"stem_md": "题干"},
                    error_type="计算失误",
                    wrong_count=3,
                    is_mastered=i % 2 == 0,
                )
            )
        db.add(
            WrongQuestion(
                user_id=uid,
                question_snapshot={"stem_md": "旧题"},
                error_type="过期",
                last_wrong_at=first - timedelta(seconds=1),
            )
        )
    x = (await client.get("/learning/memory?days=7")).json()["evidence"]
    assert x["assessed_points"] == 1 and x["knowledge_points"] == 2 and x["average_mastery"] == 70
    assert (
        x["practice_attempts"] == 2
        and x["fully_correct"] == 1
        and x["lowest_mastery"][0]["name"] == "数论"
    )
    assert x["wrong_questions"] == 25 and x["unresolved"] == 13
    assert x["top_error_types"][0] == {"name": "计算失误", "count": 24, "unresolved": 12}
    assert x["focus_seconds"] == 600 and x["focus_completed"] == 1
    y = (await client.get("/learning/memory?days=30")).json()["evidence"]
    assert y["wrong_questions"] == 26 and y["focus_seconds"] == 1500
    await signup(client, "second")
    data = (await client.get("/learning/memory")).json()["evidence"]
    assert (
        data["average_mastery"] is None
        and data["wrong_questions"] == data["practice_attempts"] == data["focus_seconds"] == 0
    )


async def test_evaluation_snapshot_stale_rejection_and_clear(client, monkeypatch):
    uid = await signup(client)
    await client.post("/tasks", json={"title": "复习", "scheduled_date": today().isoformat()})

    async def model(prompt, schema):
        assert "statistics" in prompt and schema == Evaluation
        return Evaluation(
            summary="保持练习", evidence=["一条任务"], actions=["完成复习"], limitations="尚无作答"
        )

    monkeypatch.setattr(learning, "structured", model)
    report = (await client.post("/learning/evaluate", json={"days": 30})).json()
    assert report["evidence_snapshot"]["tasks"]["total"] == 1
    assert "memory" not in report["evidence_snapshot"]

    async def fail(*args):
        raise HTTPException(502, "服务中断")

    monkeypatch.setattr(learning, "structured", fail)
    assert (await client.post("/learning/evaluate", json={})).status_code == 502

    async def changed(prompt, schema):
        await client.post("/tasks", json={"title": "新任务", "scheduled_date": today().isoformat()})
        return await model(prompt, schema)

    monkeypatch.setattr(learning, "structured", changed)
    assert (await client.post("/learning/evaluate", json={})).status_code == 409
    turn = Turn(uid, Ask(mode="rag", question="复习建议"), app.state.test_factory, "assessment")
    await load_profile(turn)
    assert turn.profile["previous_assessment"]["summary"] == "保持练习"
    assert (await client.get("/learning/memory")).json()["stage_report"] == report
    assert (await client.delete("/learning/evaluate")).status_code == 204
    await load_profile(turn)
    assert "previous_assessment" not in turn.profile
    async with app.state.test_factory() as db:
        assert not await db.scalar(
            select(UserProfile.stage_report).where(UserProfile.user_id == uid)
        )
