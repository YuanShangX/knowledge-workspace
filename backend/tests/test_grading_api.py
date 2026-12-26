import json
from io import BytesIO

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from PIL import Image, ImageDraw

from app.ai import llm
from app.core.settings import settings
from app.main import app
from app.services import grading_queue
from tests.test_library_api import pdf_data, signup

pytestmark = pytest.mark.asyncio


def photo(fmt="PNG"):
    image = Image.new("RGB", (640, 320), "white")
    ImageDraw.Draw(image).text((60, 100), "1) 3 + 4 = 8", fill="black", font_size=40)
    buffer = BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def upload(client, files):
    return client.post(
        "/grading",
        files=[("files", (name, body)) for name, body in files],
        data={"title": "练习一", "subject": "数学"},
    )


async def test_real_files_preserve_bytes_and_reject_foreign_access(client, tmp_path, monkeypatch):
    await signup(client)
    image = photo("JPEG")
    assert (await upload(client, [("photo.jpg", image), ("bad.png", b"X")])).status_code == 422
    assert not any(f.is_file() for f in tmp_path.rglob("*"))
    assert (await upload(client, [("文档.md", b"content")])).status_code == 422
    monkeypatch.setattr(settings(), "grading_max_pages", 2)
    files = [("作业.jpg", image), ("习题.pdf", pdf_data())]
    assert (await upload(client, files)).status_code == 413
    monkeypatch.setattr(settings(), "grading_max_pages", 3)
    created = await upload(client, files)
    assert created.status_code == 202, created.text
    assert created.json()["page_count"] == 3
    url = "/grading/" + str(created.json()["id"])
    assert (await client.get(url + "/files/0")).content == image
    assert (await client.get(url + "/files/1/2")).content.startswith(b"\x89PNG")
    assert (await client.get(url + "/files/0/2")).status_code == 404
    assert (await client.get(url + "/files/-1/1")).status_code == 404
    assert "path" not in (await client.get(url)).json()["files"][0]
    assert (await client.post(url + "/retry")).status_code == 409
    await signup(client, "another")
    assert (await client.get("/grading")).json() == []
    for path in [url, url + "/files/1", url + "/files/1/1"]:
        assert (await client.get(path)).status_code == 404
    assert (
        await client.post(url + "/wrong", json={"item_ids": [1], "confirmed": True})
    ).status_code == 404


def mark(point, confidence=0.95):
    return {
        "question_no": "1",
        "judgment": "wrong",
        "bbox": [0.38, 0.29, 0.49, 0.48],
        "confidence": confidence,
        "short_comment": "加法出错",
        "error_type": "计算失误",
        "detailed_explanation": "三加四得七",
        "reference_answer": "7",
        "ocr_question_text": "3 + 4 = ?",
        "student_answer_text": "8",
        "knowledge_point_id": point,
    }


async def test_graph_isolation_confirmation_and_once_only(client, monkeypatch):
    await signup(client)
    point = (await client.post("/knowledge", json={"name": "整数加法"})).json()["id"]
    created = (await upload(client, [("图.png", photo())])).json()
    url = f"/grading/{created['id']}"
    seen = []

    async def visual(prompt, schema, *, image):
        seen.append(prompt)
        assert image.startswith("data:image/png;base64,")
        row = mark(point, 0.4)
        if len(seen) == 1:
            row["bbox"][2] = 1.02
        correct = {**mark(point), "question_no": "2", "judgment": "correct", "error_type": None}
        return json.dumps({"page_no": 1, "items": [row, correct]})

    async def report(prompt):
        return "注意核对加法。"

    monkeypatch.setattr(llm, "request_json", visual)
    monkeypatch.setattr(llm, "complete", report)
    saver = InMemorySaver()
    factory = app.state.test_factory
    job = await grading_queue.claim(factory)
    await grading_queue.process(factory, job, saver)
    assert len(seen) == 2
    assert saver.get({"configurable": {"thread_id": f"grading:{job.id}"}})
    assert not saver.get({"configurable": {"thread_id": f"chat:{job.id}"}})
    detail = (await client.get(url)).json()
    assert (
        detail["status"] == "completed"
        and detail["wrong_count"] == 1
        and detail["processed_pages"] == 1
    )
    wrong, right = detail["items"]
    assert wrong["needs_review"]
    assert (await client.get("/practice/wrong")).json() == []
    assert (await client.get("/knowledge")).json()[0]["practice_count"] == 0
    payload = {"item_ids": [wrong["id"]], "confirmed": True}
    assert (
        await client.post(url + "/wrong", json={**payload, "confirmed": False})
    ).status_code == 422
    assert (await client.post(url + "/wrong", json=payload)).status_code == 409
    assert (
        await client.post(url + "/wrong", json={**payload, "item_ids": [right["id"]]})
    ).status_code == 422
    edit = {
        k: v
        for k, v in mark(point).items()
        if k not in {"confidence", "bbox", "short_comment", "question_no"}
    }
    target = url + "/items/" + str(wrong["id"])
    assert (await client.patch(target, json=edit)).status_code == 200
    assert (await client.post(url + "/wrong", json=payload)).json()["saved"] == 1
    assert (await client.post(url + "/wrong", json=payload)).json()["saved"] == 0
    assert (await client.patch(target, json=edit)).status_code == 409
    snapshot = (await client.get("/practice/wrong")).json()[0]["snapshot"]
    assert snapshot["correct_answer"] == "7" and snapshot["submission_id"] == job.id
    stats = (await client.get("/knowledge")).json()[0]
    assert stats["mastery_score"] == 0 and stats["wrong_count"] == stats["practice_count"] == 1


async def test_failed_page_retries_only_unfinished_part(client, monkeypatch):
    await signup(client)
    job = (await upload(client, [("图.png", photo()), ("图2.png", photo())])).json()
    url = "/grading/" + str(job["id"])
    calls = []

    async def visual(prompt, schema, *, image):
        calls.append(prompt)
        if 2 <= len(calls) <= 4:
            return json.dumps({"page_no": 1, "items": [{**mark(None), "bbox": [True, "0", 1, 1]}]})
        return json.dumps({"page_no": 1, "items": [mark(None)]})

    async def report(prompt):
        return "评价"

    monkeypatch.setattr(llm, "request_json", visual)
    monkeypatch.setattr(llm, "complete", report)
    factory = app.state.test_factory
    saver = InMemorySaver()
    await grading_queue.process(factory, await grading_queue.claim(factory), saver)
    result = (await client.get(url)).json()
    assert result["processed_pages"] == 1 and result["status"] == "failed" and not result["items"]
    assert len(calls) == 4
    assert (await client.post(url + "/retry")).status_code == 202
    await grading_queue.process(factory, await grading_queue.claim(factory), saver)
    result = (await client.get(url)).json()
    assert len(calls) == 5 and result["status"] == "completed" and result["total_questions"] == 2
    assert [i["file_index"] for i in result["items"]] == [0, 1]
