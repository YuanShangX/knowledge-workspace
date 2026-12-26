import asyncio
from uuid import uuid4

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.ai.graphs import review
from app.main import app
from app.models import ChatMessage
from app.schemas.review import ReviewJob
from app.services import review_jobs
from tests.test_library_api import signup

pytestmark = pytest.mark.asyncio


@pytest.fixture
def client(committed_client):
    return committed_client


@pytest_asyncio.fixture
async def jobs(client, monkeypatch):
    async with review_jobs.ReviewJobs(app.state.test_factory) as registry:
        monkeypatch.setattr(app.state, "review_jobs", registry, raising=False)
        yield registry


async def setup_request(client, content="复习操作系统"):
    uid = await signup(client)
    key = (await client.post("/chats", json={"title": "导读"})).json()["id"]
    async with app.state.test_factory.begin() as db:
        db.add(ChatMessage(session_id=key, role="user", mode_used="general", content=content))
    return uid, {"title": "章节复习", "session_id": key}


async def test_long_review_progress_no_duplicates_and_no_cancel_after_save(
    client, jobs, monkeypatch
):
    uid, data = await setup_request(client, "知识图谱" * 8000 + "末尾证据")
    writing, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def complete(prompt, **kwargs):
        assert "实际来源共 0 份文档、1 段对话" in prompt
        calls.append(prompt)
        if len(calls) == 1:
            writing.set()
            await release.wait()
        return "总结" + ("末尾证据" if "末尾证据" in prompt else "")

    monkeypatch.setattr(review, "complete", complete)
    saved = review.notes.create_note
    saving, finish = asyncio.Event(), asyncio.Event()

    async def save(*args, **kwargs):
        saving.set()
        await finish.wait()
        return await saved(*args, **kwargs)

    monkeypatch.setattr(review.notes, "create_note", save)
    assert (await client.get("/reviews/jobs/current")).json() is None
    result = await client.post("/reviews/jobs", json=data)
    assert result.status_code == 202
    key = result.json()["id"]
    await asyncio.wait_for(writing.wait(), timeout=5)
    current = (await client.get("/reviews/jobs/current")).json()
    assert "1 / 2" in current["message"] and current["status"] == "running"
    assert "末尾证据" not in str(current)
    assert (await client.post("/reviews/jobs", json=data)).status_code == 409
    release.set()
    await asyncio.wait_for(saving.wait(), timeout=5)
    assert jobs.current(uid).status == "saving"
    assert (await client.post(f"/reviews/jobs/{key}/cancel")).status_code == 409
    task = jobs.tasks[uid]
    finish.set()
    await asyncio.wait_for(task, timeout=5)
    result = (await client.get("/reviews/jobs/current")).json()
    assert result["status"] == "completed" and len(calls) == 3
    assert "末尾证据" in calls[-1]
    notes = (await client.get("/notes")).json()
    assert len(notes) == 1 and notes[0]["id"] == result["note_id"]
    assert (await client.post(f"/reviews/jobs/{key}/cancel")).status_code == 409


async def test_stop_background_review_and_tenant_isolation(client, jobs, monkeypatch):
    uid, data = await setup_request(client)
    doing = asyncio.Event()

    async def complete(prompt, **kwargs):
        doing.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(review, "complete", complete)
    key = (await client.post("/reviews/jobs", json=data)).json()["id"]
    await asyncio.wait_for(doing.wait(), timeout=5)
    endpoint = f"/reviews/jobs/{key}/cancel"
    await signup(client, "another")
    assert (await client.get("/reviews/jobs/current")).json() is None
    assert (await client.post(endpoint)).status_code == 404
    assert jobs.current(uid).status == "running"
    await client.post("/auth/login", json={"username": "tester", "password": "test-password"})
    assert (await client.post(f"/reviews/jobs/{uuid4()}/cancel")).status_code == 404
    stopped = (await client.post(endpoint)).json()
    assert stopped["status"] == "cancelled" and uid not in jobs.tasks
    assert (await client.get("/notes")).json() == []
    assert (await client.get("/library")).json()["documents"] == []


async def test_failed_job_can_be_retried_without_inserting_a_note(client, jobs, monkeypatch):
    uid, data = await setup_request(client)

    async def unavailable(*args, **kwargs):
        raise HTTPException(503, "模型暂时不可用")

    monkeypatch.setattr(review, "complete", unavailable)
    key = (await client.post("/reviews/jobs", json=data)).json()["id"]
    if task := jobs.tasks.get(uid):
        await task
    first = jobs.current(uid)
    assert first.status == "failed" and first.message == "模型暂时不可用"
    assert (await client.get("/notes")).json() == []
    later = (await client.post("/reviews/jobs", json=data)).json()
    assert later["id"] != key
    if task := jobs.tasks.get(uid):
        await task
    assert (await client.post(f"/reviews/jobs/{key}/cancel")).status_code == 404
    assert (await client.get("/notes")).json() == []


async def test_condense_skips_short_material_and_converges_for_multiple_rounds(monkeypatch):
    job = ReviewJob(title="全库导读")
    progress = []

    async def summarize(prompt):
        progress.append(job.message)
        return "新" * 5000

    monkeypatch.setattr(review, "complete", summarize)
    assert await review.condense("短内容", "", job) == "短内容" and not progress
    text = await review.condense("复" * 170000, "", job)
    assert "第 2 轮" in progress[-1] and len(text) < 28000


async def test_cancel_before_execution_and_shutdown(monkeypatch):
    from app.schemas.review import Review

    data = Review(title="读书笔记", session_id=1)
    ready = asyncio.Event()
    cleaned = asyncio.Event()

    async def run(*args):
        try:
            ready.set()
            await asyncio.Event().wait()
        finally:
            cleaned.set()

    async with review_jobs.ReviewJobs(async_sessionmaker()) as jobs:
        monkeypatch.setattr(jobs, "run", run)
        first = jobs.start(1, data)
        assert (await jobs.cancel(1, first.id)).status == "cancelled"
        assert not ready.is_set()
        second = jobs.start(1, data)
        await asyncio.wait_for(ready.wait(), timeout=2)
        assert first.id != second.id
    assert cleaned.is_set() and not jobs.tasks and not jobs.jobs and not jobs.expirations


async def test_long_passages_keep_all_bytes_and_prefer_source_boundaries():
    text = "《课件第 1 页》" + "课" * 23100 + "\n\n《课件第 2 页》" + "文" * 49000
    groups = [text[start:end] for start, end in review.batches(text)]
    assert groups[1].startswith("《课件第 2 页》")
    assert "".join(groups) == text and max(map(len, groups)) <= 24000


async def test_invalid_title_refused_before_start(client, jobs):
    uid, data = await setup_request(client)
    for title in [".md", "读" * 253]:
        assert (
            await client.post("/reviews/jobs", json={**data, "title": title})
        ).status_code == 422
        assert jobs.current(uid) is None
