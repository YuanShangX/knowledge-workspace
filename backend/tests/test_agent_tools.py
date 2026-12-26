"""Invoke the complete Study Agent registry with real services and tenant-scoped storage."""

import json

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.ai import llm
from app.ai.study_agent import available_tools
from app.ai.tools.base import Turn
from app.ai.tools.results import for_model
from app.core.dates import today
from app.core.settings import settings
from app.main import app
from app.rag import indexer
from app.schemas.chat import Ask
from app.services import grading_queue, wrong_book
from scripts.import_exams import import_catalogue
from tests.test_grading_api import mark, photo, upload
from tests.test_library_api import signup
from tests.test_practice_api import JUDGE, SINGLE

pytestmark = pytest.mark.asyncio
NAMES = set(
    """search_knowledge read_document list_notes read_note create_note update_note generate_review
 get_knowledge_state update_knowledge_state generate_questions save_questions list_wrong_questions summarize_wrong_questions
 grade_homework save_grading_to_wrong_book create_study_plan create_task list_tasks complete_task start_focus_timer get_study_record
 get_exam_info get_school_info""".split()
)


def tools(uid, mode="general", question="学习", **scope):
    turn = Turn(
        uid, Ask(mode=mode, question=question, **scope), app.state.test_factory, "study:test"
    )
    return turn, {tool.name: tool for tool in available_tools(turn)}


async def run(tool, **data):
    response = await tool.ainvoke(data)
    assert response.startswith(("{", "[")), (tool.name, response)
    return json.loads(response)


async def test_strict_registry_mode_routing_and_invalid_input(client):
    uid = await signup(client)
    turn, registry = tools(uid)
    assert set(registry) == NAMES and len(available_tools(turn)) == 23
    for tool in registry.values():
        schema = tool.args_schema.model_json_schema()
        assert schema["additionalProperties"] is False
        assert "uid" not in schema["properties"] and "user_id" not in schema["properties"]
        assert "参数错误" in await tool.ainvoke({"user_id": uid})
    assert len(turn.trace) == 23 and all(t["status"] == "error" for t in turn.trace)
    hidden = {
        "search_knowledge": {"query": "abc"},
        "read_document": {"document_id": 1},
        "list_notes": {},
        "read_note": {"note_id": 1},
        "generate_review": {"title": "复习", "source": "library"},
        "update_note": {"note_id": 1, "markdown": "abc"},
        "generate_questions": {"title": "测试", "count": 1, "question_types": ["judge"]},
        "create_study_plan": {
            "title": "测试计划",
            "plan_scope": "daily",
            "start_date": today().isoformat(),
        },
    }
    assert set(registry) - turn.general == set(hidden)
    for key, params in hidden.items():
        assert "不可访问资料" in await registry[key].ainvoke(params)
    encoded = for_model({"items": [{"title": "考试" * 1000} for _ in range(100)]})
    assert len(encoded) <= 14000 and json.loads(encoded)["original_counts"]["items"] == 100
    assert 0 < len(json.loads(encoded)["items"]) < 100


async def test_tools_knowledge_practice_and_tasks(client, monkeypatch):
    uid = await signup(client)
    turn, t = tools(uid)
    point = (
        await client.post("/knowledge", json={"name": "数学", "description": "受限笔记正文"})
    ).json()["id"]
    state = await run(t["get_knowledge_state"])
    assert state[0]["name"] == "数学" and "description" not in state[0]
    assert (await run(t["update_knowledge_state"], knowledge_point_id=point))["reviewed_at"]
    quiz = await run(
        t["save_questions"],
        title="选择题",
        questions=[SINGLE],
        difficulty="easy",
        knowledge_point_id=point,
    )
    question = quiz["questions"][0]
    assert "correct_answer" not in question and turn.trace[-1]["link"]["id"] == question["id"]
    assert (
        await client.post(
            f"/practice/questions/{question['id']}/submit",
            json={"answer": "A", "previous_attempt_id": None},
        )
    ).status_code == 200
    wrong = await run(t["list_wrong_questions"], mastered=False)
    assert wrong[0]["knowledge_point_id"] == point

    async def review(prompt):
        assert "2 + 2" in prompt
        return "检查加法。"

    monkeypatch.setattr(wrong_book, "complete", review)
    note = await run(t["summarize_wrong_questions"], title="错题归纳", knowledge_point_id=point)
    assert turn.trace[-1]["link"] == {"kind": "note", "id": note["id"]}
    assert "检查加法" in (await client.get("/notes/" + str(note["id"]))).text
    task = await run(
        t["create_task"],
        title="练习偶数",
        scheduled_date=today().isoformat(),
        knowledge_point_id=point,
    )
    assert (await run(t["list_tasks"]))[0]["created_by"] == "agent"
    assert turn.trace[-2]["link"]["date"] == today().isoformat()
    timer = await run(t["start_focus_timer"], planned_minutes=25, task_id=task["id"])
    assert (await run(t["get_study_record"]))["running"]["id"] == timer["id"]
    assert (await run(t["complete_task"], task_id=task["id"]))["status"] == "done"
    async with app.state.test_factory.begin() as db:
        await import_catalogue(db)
    assert (await run(t["get_school_info"], school="中山大学", major="081200"))["total"] >= 1
    assert (await run(t["get_exam_info"], query="四六级"))["items"]
    assert all(record["status"] == "done" for record in turn.trace)
    other = await signup(client, "another")
    _, t = tools(other)
    assert "未完成" in await t["complete_task"].ainvoke({"task_id": task["id"]})
    assert "未完成" in await t["update_knowledge_state"].ainvoke({"knowledge_point_id": point})
    assert not await run(t["list_wrong_questions"])


@pytest.mark.skipif(
    not (settings().model_root / "bge-m3" / "model.onnx").exists(), reason="需要本地 BGE 权重"
)
async def test_read_write_scope_and_checked_graph_tools(client, monkeypatch):
    uid = await signup(client)
    factory = app.state.test_factory
    for field in ("embedding_url", "reranker_url"):
        monkeypatch.setattr(settings(), field, None)
    root, reg = tools(uid, "rag")
    note = await run(
        reg["create_note"], title="数论", content_md="# 质数\n九可以被三整除，不是质数。"
    )
    other = await run(reg["create_note"], title="另一篇", content_md="不要包含这份资料")
    listing = await run(reg["list_notes"])
    doc_id = next(i["document_id"] for i in listing if i["id"] == note["id"])
    other_doc = next(i["document_id"] for i in listing if i["id"] == other["id"])
    scoped, t = tools(uid, "rag", document_id=doc_id)
    assert len(await run(t["list_notes"])) == 1
    assert "超出" in await t["read_note"].ainvoke({"note_id": other["id"]})
    assert "超出" in await t["update_note"].ainvoke({"note_id": other["id"], "markdown": "x"})
    assert "超出" in await t["read_document"].ainvoke({"document_id": other_doc})
    await run(t["update_note"], note_id=note["id"], markdown="因数分解")
    assert "因数分解" in (await run(t["read_note"], note_id=note["id"]))["content_md"]
    for _ in listing:
        job = await indexer.claim(factory)
        await indexer.process(factory, job)
    assert (await run(t["read_document"], document_id=doc_id))[0]["document_id"] == doc_id
    assert (await run(t["search_knowledge"], query="质数"))[0]["document_id"] == doc_id
    assert all(c["document_id"] == doc_id for c in scoped.citations)

    async def write_review(prompt, *, system):
        assert "因数分解" in prompt and "不要包含这份资料" not in prompt
        return "## 质数与因数"

    monkeypatch.setattr("app.ai.graphs.review.complete", write_review)
    assert "限制检索范围" in await t["generate_review"].ainvoke(
        {"title": "复习", "source": "library"}
    )
    assert "参数错误" in await t["generate_review"].ainvoke(
        {"title": "复习", "source": "scope", "session_id": 1}
    )
    saved = await run(t["generate_review"], title="章节复习", source="scope")
    assert scoped.trace[-1]["link"] == {"kind": "note", "id": saved["id"]}
    review_note = (await client.get(f"/notes/{saved['id']}")).json()
    assert review_note["note_type"] == "review_summary" and "数论.md" in review_note["content_md"]

    async def generate(prompt, schema):
        assert "因数分解" in prompt and "不要包含这份资料" not in prompt
        if schema.__name__ == "Batch":
            return json.dumps({"questions": [JUDGE]})
        return json.dumps(
            {
                "content_md": "学习计划",
                "tasks": [
                    {
                        "title": "复习质数",
                        "scheduled_date": today().isoformat(),
                        "estimated_minutes": 15,
                    }
                ],
            }
        )

    monkeypatch.setattr(llm, "request_json", generate)
    quiz = await run(
        t["generate_questions"],
        document_ids=[other_doc],
        title="质数",
        question_types=["judge"],
        count=1,
        paper=True,
    )
    assert scoped.trace[-1]["link"] == {"kind": "paper", "id": quiz["paper_id"]}
    plan = await run(
        t["create_study_plan"],
        title="复习",
        plan_scope="daily",
        start_date=today().isoformat(),
        daily_minutes=30,
        all_library=True,
    )
    assert plan["task_count"] == 1 and scoped.trace[-1]["link"] == {
        "kind": "plan",
        "id": plan["id"],
    }
    await client.patch(f"/documents/{doc_id}", json={"is_indexed": False})
    assert not await run(t["list_notes"])
    assert "移出索引" in await t["read_note"].ainvoke({"note_id": note["id"]})
    assert root.trace[0]["link"]["kind"] == "note"


async def test_grading_tool_uses_independent_submission_and_explicit_confirmation(
    client, monkeypatch
):
    uid = await signup(client)
    key = (await upload(client, [("图.png", photo())])).json()["id"]

    async def vision(prompt, schema, *, image):
        return json.dumps({"page_no": 1, "items": [mark(None)]})

    async def comment(prompt):
        return "检查加法"

    monkeypatch.setattr(llm, "request_json", vision)
    monkeypatch.setattr(llm, "complete", comment)
    factory = app.state.test_factory
    await grading_queue.process(factory, await grading_queue.claim(factory), InMemorySaver())
    turn, t = tools(uid)
    result = await run(t["grade_homework"], submission_id=key)
    assert turn.trace[-1]["link"] == {"kind": "grading", "id": key}
    args = {"confirmed": True, "submission_id": key, "item_ids": [result["items"][0]["id"]]}
    assert "需要用户确认" in await t["save_grading_to_wrong_book"].ainvoke(args)
    assert not await run(t["list_wrong_questions"])
    _, t = tools(uid, question=f"我确认将作业 #{key} 的全部错题导入错题本。")
    assert (await run(t["save_grading_to_wrong_book"], **args))["saved"] == 1
    assert (await run(t["save_grading_to_wrong_book"], **args))["saved"] == 0
    assert len(await run(t["list_wrong_questions"])) == 1
