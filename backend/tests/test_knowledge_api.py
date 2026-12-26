import pytest

from app.main import app
from app.services.knowledge import record
from tests.test_library_api import send, signup


@pytest.mark.asyncio
async def test_point_tree_links_state_and_isolation(client):
    uid = await signup(client)
    doc = (await send(client, [("file.md", b"content")], is_indexed=False)).json()[0]
    point = {"name": "计算机", "subject": "CS", "related_doc_ids": [doc["id"]]}
    root = (await client.post("/knowledge", json=point)).json()["id"]
    child = (
        await client.post("/knowledge", json={**point, "name": "操作系统", "parent_id": root})
    ).json()["id"]
    assert (
        await client.put("/knowledge/" + str(root), json={**point, "parent_id": child})
    ).status_code == 409
    assert (await client.post("/knowledge", json=point)).status_code == 409
    assert (await client.post("/knowledge/" + str(child) + "/assess")).status_code == 422
    async with app.state.test_factory() as db:
        await record(db, uid, child, 1)
        await record(db, uid, child, 0)
        await record(db, uid, child, 0.5)
        await db.commit()
    assert (await client.post("/knowledge/" + str(child) + "/review")).status_code == 200
    state = (await client.get("/knowledge")).json()[1]
    assert (
        state["practice_count"] == 3 and state["wrong_count"] == 2 and state["mastery_score"] == 64
    )
    assert state["last_reviewed_at"] and state["last_studied_at"]
    assert (await client.delete("/documents/" + str(doc["id"]))).status_code == 204
    assert (await client.delete("/knowledge/" + str(root))).status_code == 204
    state = (await client.get("/knowledge")).json()[0]
    assert state["parent_id"] is None and state["related_doc_ids"] == []
    await signup(client, "bob2")
    assert (await client.get("/knowledge")).json() == []
    assert (
        await client.post("/knowledge", json={"name": "无权", "parent_id": child})
    ).status_code == 404
    assert (await client.delete("/knowledge/" + str(child))).status_code == 404


@pytest.mark.asyncio
async def test_outline_import_atomic(client):
    await signup(client)
    file = (await send(client, [("x.md", b"content")], is_indexed=False)).json()[0]
    first = {"name": "章节", "description": "主题", "document_ids": [file["id"]]}
    bad = {**first, "name": "内容", "parent_name": "章节", "document_ids": [9999]}
    assert (
        await client.post("/knowledge/import", json={"subject": "课程", "topics": [first, bad]})
    ).status_code == 404
    assert (await client.get("/knowledge")).json() == []
    assert (
        await client.post(
            "/knowledge/import",
            json={"subject": "课程", "topics": [first, {**bad, "document_ids": [file["id"]]}]},
        )
    ).status_code == 201
