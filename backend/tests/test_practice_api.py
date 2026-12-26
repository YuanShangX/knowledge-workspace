import json
from datetime import timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.ai import llm
from app.ai.graphs.validated import generate_checked
from app.core.dates import today
from app.main import app
from app.schemas.practice import Batch, GeneratedItem, SaveQuestions
from app.services import practice, scoring
from tests.test_library_api import signup

SINGLE = dict(
    question_type="single",
    stem_md="2 + 2 = ?",
    options=["1", "4", "6"],
    correct_answer="B",
    explanation_md="2 加 2 等于 4",
)
MULTI = dict(
    question_type="multiple",
    stem_md="找出偶数",
    options=["2", "4", "7"],
    correct_answer="BA",
    explanation_md="2 和 4 均为偶数",
)
JUDGE = dict(
    question_type="judge",
    stem_md="9 是质数",
    correct_answer="错误",
    explanation_md="9 等于 3 的平方",
)
SHORT = dict(
    question_type="short",
    stem_md="解释偶数",
    correct_answer="可被 2 整除的整数",
    explanation_md="定义和整数范围各占一半",
)


async def create(client, questions, *, paper=False):
    uid = await signup(client)
    point = (await client.post("/knowledge", json={"name": "数论"})).json()["id"]
    async with app.state.test_factory() as db:
        response = await practice.save(
            db,
            uid,
            SaveQuestions(
                title="测试",
                knowledge_point_id=point,
                questions=questions,
                difficulty="medium",
                paper=paper,
            ),
        )
    return point, response["paper_id"], [q["id"] for q in response["questions"]]


@pytest.mark.asyncio
async def test_blind_paper_scoring_and_no_second_submission(client):
    point, paper, ids = await create(client, [SINGLE, MULTI, JUDGE], paper=True)
    url = f"/practice/papers/{paper}"
    assert (await client.get("/practice")).json()["questions"] == []
    assert (await client.get(f"/practice/questions/{ids[0]}")).status_code == 409
    assert (
        await client.post(
            f"/practice/questions/{ids[0]}/submit",
            json={"answer": "A", "previous_attempt_id": None},
        )
    ).status_code == 409
    draft = (await client.get(url)).json()
    assert all(
        "correct_answer" not in q and "explanation_md" not in q and q["result"] is None
        for q in draft["items"]
    )
    assert (await client.post(url + "/submit", json={"answers": {ids[0]: "A"}})).status_code == 422
    answers = {"answers": dict(zip(ids, ["A", "B,A", "错误"], strict=True))}
    res = await client.post(url + "/submit", json=answers)
    assert res.status_code == 200, res.text
    completed = res.json()
    assert completed["obtained_score"] == 66.66 and completed["status"] == "completed"
    assert completed["items"][0]["result"]["correct_answer"] == "B"
    assert (await client.post(url + "/submit", json=answers)).status_code == 409
    assert (await client.get(url)).json() == completed
    stats = (await client.get("/knowledge")).json()[0]
    assert stats["mastery_score"] == 51 and stats["practice_count"] == 3
    wrong = (
        await client.get("/practice/wrong", params={"knowledge_point_id": point, "mastered": False})
    ).json()
    assert len(wrong) == 1 and wrong[0]["snapshot"]["correct_answer"] == "B"
    await signup(client, "bob2")
    assert (await client.get(url)).status_code == 404
    assert (await client.get(f"/practice/questions/{ids[0]}")).status_code == 404
    assert (await client.get("/practice/wrong")).json() == []
    assert (
        await client.patch("/practice/wrong/" + str(wrong[0]["id"]), json={"reviewed": True})
    ).status_code == 404


@pytest.mark.asyncio
async def test_repractice_filters_mastered_and_duplicate(client):
    _, _, ids = await create(client, [MULTI])
    url = f"/practice/questions/{ids[0]}/submit"
    answer = {"answer": "A", "previous_attempt_id": None}
    assert (await client.post(url, json={**answer, "answer": "DD"})).status_code == 422
    result = (await client.post(url, json=answer)).json()
    assert result["score"] == 0
    assert (await client.post(url, json=answer)).status_code == 409
    wrong = "/practice/wrong"
    day = today().isoformat()
    data = (await client.get(wrong, params={"start": day, "end": day, "error_type": "漏选"})).json()
    assert len(data) == 1
    assert (
        await client.get(wrong, params={"start": (today() + timedelta(days=1)).isoformat()})
    ).json() == []
    assert (
        await client.get(wrong, params={"start": "2026-04-10", "end": "2026-04-01"})
    ).status_code == 422
    patch = wrong + "/" + str(data[0]["id"])
    assert (
        await client.patch(
            patch, json={"is_mastered": True, "reviewed": True, "error_type": "审题偏差"}
        )
    ).status_code == 200
    assert not (await client.get(wrong, params={"mastered": False})).json()
    assert (
        await client.post(url, json={**answer, "previous_attempt_id": result["id"]})
    ).status_code == 200
    errors = (await client.get(wrong, params={"mastered": False})).json()
    assert len(errors) == 1 and errors[0]["wrong_count"] == 2 and errors[0]["review_count"] == 2
    assert (
        await client.post(wrong + "/summarize", json={"title": "无", "mastered": True})
    ).status_code == 422


@pytest.mark.asyncio
async def test_no_partial_write_if_ai_grading_failed(client, monkeypatch):
    _, paper, ids = await create(client, [SINGLE, SHORT], paper=True)
    url = f"/practice/papers/{paper}"

    async def unavailable(*args):
        raise HTTPException(502, "测试服务中断")

    monkeypatch.setattr(scoring, "structured", unavailable)
    res = await client.post(url + "/submit", json={"answers": {ids[0]: "A", ids[1]: "答案"}})
    assert res.status_code == 502
    assert (await client.get(url)).json()["status"] == "draft"
    assert (await client.get("/knowledge")).json()[0]["practice_count"] == 0
    assert (await client.get("/practice/wrong")).json() == []


@pytest.mark.asyncio
async def test_graph_validation_retries_and_no_corrupt_writes(monkeypatch):
    attempts = []
    writes = []

    async def prepare():
        return "测试"

    async def generate(prompt, schema):
        attempts.append(prompt)
        return json.dumps({"questions": [SINGLE]}) if len(attempts) == 3 else '{"questions":[]}'

    async def save(batch):
        writes.append(batch)
        return {"ok": True}

    monkeypatch.setattr(llm, "request_json", generate)
    assert await generate_checked("test", Batch, prepare, lambda b: None, save) == {"ok": True}
    assert len(attempts) == 3 and len(writes) == 1
    with pytest.raises(HTTPException):
        await generate_checked("test", Batch, prepare, lambda b: None, save)
    assert len(attempts) == 6 and len(writes) == 1
    for bad in [
        {**SINGLE, "options": ["1", "1"]},
        {**MULTI, "correct_answer": "A"},
        {**JUDGE, "correct_answer": "?"},
        {**SHORT, "stem_md": " "},
    ]:
        with pytest.raises(ValidationError):
            GeneratedItem.model_validate(bad)


@pytest.mark.asyncio
async def test_generation_requires_selected_evidence(client):
    await signup(client)
    data = {"title": "测试", "count": 1, "question_types": ["single"]}
    assert (await client.post("/practice/generate", json=data)).status_code == 422
    assert (
        await client.post("/practice/generate", json={**data, "document_ids": [999]})
    ).status_code == 404
    assert (await client.get("/practice")).json() == {"papers": [], "questions": []}


@pytest.mark.asyncio
async def test_two_connections_cannot_grade_twice(test_settings, migrations):
    import asyncio
    from uuid import uuid4

    from sqlalchemy import delete, func, select
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.core.session import create_engine
    from app.models import QuestionAttempt, User, WrongQuestion
    from app.schemas.practice import SubmitPaper

    engine = create_engine(test_settings)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        user = User(username="concurrent-" + uuid4().hex, password_hash="test-only")
        db.add(user)
        await db.flush()
        uid = user.id
        response = await practice.save(
            db,
            uid,
            SaveQuestions(title="并发测试", questions=[SINGLE], difficulty="easy", paper=True),
        )

    async def submit():
        async with factory() as db:
            data = SubmitPaper(answers={response["questions"][0]["id"]: "A"})
            try:
                # Bypass the local in-flight guard to exercise the actual database lock.
                await scoring._submit_paper(db, uid, response["paper_id"], data)
                return 200
            except HTTPException as exc:
                return exc.status_code

    try:
        statuses = await asyncio.gather(submit(), submit())
        assert sorted(statuses) == [200, 409]
        async with factory() as db:
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(QuestionAttempt)
                    .where(QuestionAttempt.user_id == uid)
                )
                == 1
            )
            assert (
                await db.scalar(
                    select(WrongQuestion.wrong_count).where(WrongQuestion.user_id == uid)
                )
                == 1
            )
    finally:
        async with factory() as db:
            await db.execute(delete(User).where(User.id == uid))
            await db.commit()
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("paper", [False, True])
async def test_pending_score_visible_and_only_one_model_request(
    committed_client, monkeypatch, paper
):
    import asyncio

    from app.schemas.practice import Rubric

    client = committed_client
    _, exam, ids = await create(client, [SHORT], paper=paper)
    base = f"/practice/papers/{exam}" if paper else f"/practice/questions/{ids[0]}"
    answer = "偶数是能被 2 整除的整数"
    payload = (
        {"answers": {ids[0]: answer}} if paper else {"answer": answer, "previous_attempt_id": None}
    )
    started, release = asyncio.Event(), asyncio.Event()
    calls = 0

    async def score(*args):
        nonlocal calls
        calls += 1
        started.set()
        await release.wait()
        return Rubric(percentage=100, feedback="回答正确", error_type=None)

    monkeypatch.setattr(scoring, "structured", score)
    assert not (await client.get(base)).json()["grading"]
    first = asyncio.create_task(client.post(base + "/submit", json=payload))
    try:
        await asyncio.wait_for(started.wait(), timeout=5)
        pending = (await client.get(base)).json()
        assert pending["grading"] and "correct_answer" not in str(pending)
        other = await asyncio.wait_for(client.post(base + "/submit", json=payload), timeout=5)
        assert other.status_code == 409 and "正在判分" in other.text
        assert calls == 1
    finally:
        release.set()
        completed = await asyncio.wait_for(first, timeout=5)
    assert completed.status_code == 200
    assert not (await client.get(base)).json()["grading"]
    assert (await client.post(base + "/submit", json=payload)).status_code == 409
    assert calls == 1
    assert (await client.get("/knowledge")).json()[0]["practice_count"] == 1


@pytest.mark.asyncio
async def test_cancelled_grading_releases_guard_no_partial_scores(client, monkeypatch):
    import asyncio

    _, exam, ids = await create(client, [SHORT], paper=True)
    base = f"/practice/papers/{exam}"
    started = asyncio.Event()

    async def score(*args):
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(scoring, "structured", score)
    task = asyncio.create_task(client.post(base + "/submit", json={"answers": {ids[0]: "作答"}}))
    await asyncio.wait_for(started.wait(), timeout=5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    detail = (await client.get(base)).json()
    assert detail["status"] == "draft" and not detail["grading"]
    assert detail["items"][0]["result"] is None
    assert (await client.get("/knowledge")).json()[0]["practice_count"] == 0
    assert (
        await client.post("/practice/wrong/summarize", json={"title": ".md"})
    ).status_code == 422
