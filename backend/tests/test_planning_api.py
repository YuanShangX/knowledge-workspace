from datetime import UTC, datetime, timedelta

import pytest

from app.ai.graphs import plan_graph
from app.core.dates import midnight, today
from app.main import app
from app.models import FocusSession
from app.schemas.planning import BuildPlan, GeneratedPlan
from app.services import focus, plans, timer_worker
from tests.test_library_api import signup

pytestmark = pytest.mark.asyncio


def new_task(title="单词复习"):
    return {"scheduled_date": today().isoformat(), "estimated_minutes": 25, "title": title}


async def test_task_crud_and_timing(client):
    await signup(client)
    assert (await client.post("/tasks", json={**new_task(), "title": "  "})).status_code == 422
    task = (await client.post("/tasks", json=new_task())).json()
    url = f"/tasks/{task['id']}"
    assert task["created_by"] == "user" and task["status"] == "todo"
    assert (await client.patch(url, json={"title": "复习词汇"})).json()["title"] == "复习词汇"
    assert (await client.patch(url, json={"status": None})).status_code == 422
    timer = {"planned_minutes": 50, "task_id": task["id"]}
    assert (await client.post("/focus", json={**timer, "planned_minutes": 1})).status_code == 422
    running = (await client.post("/focus", json=timer)).json()
    assert (await client.post("/focus", json=timer)).status_code == 409
    assert (await client.delete(url)).status_code == 409
    assert (await client.get("/focus")).json()["running"]["id"] == running["id"]
    assert (await client.get("/tasks", params={"status": "in_progress"})).json()[0]["id"] == task[
        "id"
    ]
    stop = f"/focus/{running['id']}/stop"
    first = (await client.post(stop)).json()
    assert first["status"] == "aborted" and first == (await client.post(stop)).json()
    complete = (await client.patch(url, json={"status": "done"})).json()
    assert complete["completed_at"]
    assert (await client.patch(url, json={"status": "done"})).json() == complete
    assert (await client.post("/focus", json=timer)).status_code == 409
    info = (await client.get("/focus/record")).json()
    assert info["day"]["tasks"] == {"total": 1, "done": 1, "rate": 100}
    assert info["week"]["completed"] == 0
    assert (await client.patch(url, json={"status": "todo"})).json()["completed_at"] is None
    assert (await client.delete(url)).status_code == 204
    assert (await client.get("/focus/record")).json()["sessions"][0]["task_id"] is None


async def test_server_timer_expiry_cross_midnight_and_tenants(client):
    uid = await signup(client)
    task = (await client.post("/tasks", json=new_task())).json()
    timer = (
        await client.post("/focus", json={"planned_minutes": 25, "task_id": task["id"]})
    ).json()
    factory = app.state.test_factory
    async with factory() as db:
        row = await db.get(FocusSession, timer["id"])
        row.started_at = datetime.now(UTC) - timedelta(minutes=27)
        await db.commit()
    await timer_worker.expire(factory)
    rec = (await client.get("/focus/record")).json()
    assert not rec["running"] and rec["sessions"][0]["actual_seconds"] == 1500
    async with factory() as db:
        row = await db.get(FocusSession, timer["id"])
        row.started_at = midnight(today()) - timedelta(minutes=15)
        row.ended_at = midnight(today()) + timedelta(minutes=10)
        stats = await focus.totals(db, uid, today(), today(), row.ended_at, [row])
        assert stats["seconds"] == 600 and stats["completed"] == 1
    await signup(client, "someone")
    assert (await client.get("/tasks")).json() == []
    assert (await client.post(f"/focus/{timer['id']}/stop")).status_code == 404
    assert (
        await client.post("/focus", json={"task_id": task["id"], "planned_minutes": 25})
    ).status_code == 404
    assert (await client.delete(f"/tasks/{task['id']}")).status_code == 404


async def test_plan_write_revision_archive_and_completion(client):
    uid = await signup(client)
    spec = BuildPlan(title="日计划", plan_scope="daily", start_date=today(), daily_minutes=100)
    generated = GeneratedPlan(content_md="安排", tasks=[new_task(), new_task("每日精读")])
    async with app.state.test_factory() as db:
        plan = await plans.save(db, uid, spec, {"commitments": []}, generated)
    path = f"/plans/{plan['id']}"
    tasks = (await client.get(path)).json()["tasks"]
    first, second = [f"/tasks/{task['id']}" for task in tasks]
    assert (
        await client.patch(
            first, json={"scheduled_date": (today() + timedelta(days=1)).isoformat()}
        )
    ).status_code == 422
    assert (await client.patch(first, json={"status": "done"})).status_code == 200
    assert (await client.get(path)).json()["completion_rate"] == 50
    spec.replace_plan_id = plan["id"]
    async with app.state.test_factory() as db:
        booked = await plans.commitments(db, uid, spec)
        assert plans.capacities(spec, 100, booked) == {today().isoformat(): 75}
        updated = await plans.save(
            db,
            uid,
            spec,
            {"commitments": booked},
            GeneratedPlan(content_md="新安排", tasks=[new_task("二轮精读")]),
        )
    assert (await client.get(path)).json()["status"] == "archived"
    assert (await client.delete(second)).status_code == 409
    assert len((await client.get("/tasks")).json()) == 2
    assert (await client.post(f"/plans/{updated['id']}/archive")).status_code == 200
    assert [t["status"] for t in (await client.get("/tasks")).json()] == ["done"]
    await signup(client, "test2")
    assert (await client.get(path)).status_code == 404
    assert (await client.get("/plans")).json() == []


async def test_plan_validation_before_write(client):
    await signup(client)
    data = {
        "title": "操作系统",
        "plan_scope": "weekly",
        "start_date": today().isoformat(),
        "all_library": True,
    }
    assert (await client.post("/plans", json=data)).status_code == 422
    assert (await client.post("/plans", json={**data, "daily_minutes": 45})).status_code == 422
    assert (
        await client.post(
            "/plans",
            json={
                **data,
                "daily_minutes": 45,
                "start_date": (today() - timedelta(days=2)).isoformat(),
            },
        )
    ).status_code == 422
    assert (await client.post("/plans", json={**data, "plan_scope": "stage"})).status_code == 422
    snapshot = {"knowledge": [], "available_minutes": {today().isoformat(): 30}}
    for task in [
        {**new_task(), "estimated_minutes": 31},
        {**new_task(), "knowledge_point_id": 7123},
        {**new_task(), "scheduled_date": (today() + timedelta(days=1)).isoformat()},
    ]:
        with pytest.raises(ValueError):
            plan_graph.check_plan(GeneratedPlan(content_md="X", tasks=[task]), snapshot)
    assert (await client.get("/plans")).json() == []


async def test_plan_uses_real_sources_goals_errors_and_available_time(client, monkeypatch):
    import json

    from app.ai import llm
    from app.core.settings import settings
    from app.models import Document, DocumentChunk, WrongQuestion
    from app.services import knowledge

    if not (settings().model_root / "bge-m3" / "model.onnx").exists():
        pytest.skip("需安装本地模型")
    monkeypatch.setattr(settings(), "embedding_url", None)
    monkeypatch.setattr(settings(), "reranker_url", None)
    uid = await signup(client)
    day = today()
    target = day + timedelta(days=90)
    assert (
        await client.put(
            "/auth/profile",
            json={
                "target_exam_type": "考研",
                "target_exam_date": target.isoformat(),
                "daily_study_minutes": 60,
            },
        )
    ).status_code == 200
    point = (await client.post("/knowledge", json={"name": "链表"})).json()["id"]
    task = (await client.post("/tasks", json=new_task())).json()
    await client.patch(f"/tasks/{task['id']}", json={"status": "done"})
    async with app.state.test_factory() as db:
        await knowledge.record(db, uid, point, 0.45)
        db.add(
            WrongQuestion(
                user_id=uid,
                knowledge_point_id=point,
                question_snapshot={"stem_md": "链表删除"},
                error_type="指针位置错误",
                wrong_count=3,
            )
        )
        doc = Document(
            user_id=uid,
            file_name="算法.md",
            file_type="md",
            file_size=20,
            storage_path="test.md",
            parse_status="ready",
        )
        db.add(doc)
        await db.flush()
        db.add(
            DocumentChunk(
                user_id=uid,
                document_id=doc.id,
                chunk_index=0,
                content="复习链表删除和头节点保留",
                embedding=[1.0] + [0.0] * 1023,
            )
        )
        await db.commit()

    async def generate(prompt, schema):
        assert "复习链表删除和头节点保留" in prompt and "指针位置错误" in prompt
        return json.dumps(
            {
                "content_md": "# 链表\n\n按现有进度分两天完成。",
                "tasks": [
                    {**new_task("链表删除"), "knowledge_point_id": point},
                    {
                        **new_task("手写代码"),
                        "scheduled_date": (day + timedelta(days=1)).isoformat(),
                    },
                ],
            }
        )

    monkeypatch.setattr(llm, "request_json", generate)
    response = await client.post(
        "/plans",
        json={
            "title": "链表",
            "plan_scope": "stage",
            "start_date": day.isoformat(),
            "end_date": (day + timedelta(days=1)).isoformat(),
            "document_ids": [doc.id],
        },
    )
    assert response.status_code == 201, response.text
    plan = (await client.get("/plans/" + str(response.json()["id"]))).json()
    state = plan["input_snapshot"]
    assert state["available_minutes"][day.isoformat()] == 35 and state["days_to_exam"] == 90
    assert state["knowledge"][0]["mastery_score"] == 45 and state["history"]["rate"] == 100
    assert len(plan["tasks"]) == 2 and plan["tasks"][0]["knowledge_point_id"] == point
    assert plan["content_md"] == "按现有进度分两天完成。"


async def test_replan_stale_tasks_do_not_archive_original(client):
    from fastapi import HTTPException

    uid = await signup(client)
    data = BuildPlan(title="英语", plan_scope="daily", start_date=today(), daily_minutes=60)
    exercise = GeneratedPlan(content_md="安排", tasks=[new_task()])
    async with app.state.test_factory() as db:
        old = await plans.save(db, uid, data, {"commitments": []}, exercise)
        data.replace_plan_id = old["id"]
        booked = await plans.commitments(db, uid, data)
        await db.commit()
    await client.post("/tasks", json=new_task("新增任务"))
    async with app.state.test_factory() as db:
        with pytest.raises(HTTPException) as exc:
            await plans.save(db, uid, data, {"commitments": booked}, exercise)
        assert exc.value.status_code == 409
    rows = (await client.get("/plans")).json()
    assert len(rows) == 1 and rows[0]["status"] == "active"
