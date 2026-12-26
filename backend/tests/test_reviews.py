import pytest

from tests.test_library_api import send, signup


@pytest.mark.asyncio
async def test_review_invalid_empty_or_foreign(client):
    await signup(client)
    doc = (await send(client, [("a.md", b"abc")], is_indexed=False)).json()[0]
    url = "/reviews"
    for scope, status in [
        ({}, 422),
        ({"all_library": True}, 422),
        ({"folder_ids": [99]}, 404),
        ({"document_ids": [doc["id"]]}, 409),
        ({"session_id": 123}, 404),
    ]:
        assert (await client.post(url, json={"title": "复习", **scope})).status_code == status
    await signup(client, "other")
    assert (
        await client.post(url, json={"title": "复习", "document_ids": [doc["id"]]})
    ).status_code == 404
    assert (await client.get("/notes")).json() == []


@pytest.mark.asyncio
async def test_limit_per_document_keeps_full_review_and_stale_result_is_rejected(
    client, monkeypatch
):
    from app.main import app
    from app.models import Document, DocumentChunk
    from app.services import sources

    uid = await signup(client)
    async with app.state.test_factory.begin() as db:
        docs = []
        for i in range(2):
            doc = Document(
                user_id=uid,
                file_name=f"课程{i}.md",
                file_type="md",
                file_size=30,
                storage_path=f"course{i}.md",
                parse_status="ready",
            )
            db.add(doc)
            await db.flush()
            docs.append(doc)
            db.add_all(
                [
                    DocumentChunk(
                        user_id=uid,
                        document_id=doc.id,
                        chunk_index=j,
                        content=f"文件{i}第{j}段",
                        embedding=[1.0] + [0.0] * 1023,
                    )
                    for j in range(6)
                ]
            )
        await db.flush()
        parts = await sources.passages(db, uid, docs, limit_per_doc=2)
        assert [p["snippet"] for p in parts] == [
            "文件0第0段",
            "文件0第1段",
            "文件1第0段",
            "文件1第1段",
        ]
        assert len(await sources.passages(db, uid, docs)) == 12
        selected = sources.versions(docs)
        await sources.confirm_versions(db, uid, selected)

    async def retrieve(*args, **kwargs):
        return [parts[0]]

    monkeypatch.setattr(sources, "retrieve", retrieve)
    async with app.state.test_factory() as db:
        with_top = await sources.passages(db, uid, docs, "测试", limit_per_doc=2)
        assert [p["snippet"] for p in with_top] == [
            "文件0第0段",
            "文件0第1段",
            "文件0第2段",
            "文件1第0段",
            "文件1第1段",
        ]

    async def generate(prompt, *, system):
        assert "文件1第5段" in prompt
        assert "实际来源共 2 份文档、0 段对话" in prompt
        response = await client.patch(f"/documents/{docs[0].id}", json={"is_indexed": False})
        assert response.status_code == 200
        return "已经过时的总结"

    monkeypatch.setattr("app.ai.graphs.review.complete", generate)
    result = await client.post("/reviews", json={"title": "整理课堂内容", "all_library": True})
    assert result.status_code == 409 and "参考资料发生变化" in result.text
    assert (await client.get("/notes")).json() == []


def test_review_sources_use_real_files_and_compact_exact_page_ranges():
    from app.ai.graphs.review import review_material

    hits = [
        {"document_id": key, "file_name": name, "page_no": page, "snippet": "正文"}
        for key, name, pages in [
            (2, "同名.pdf", [5, 1, 2, 4, 5, 8]),
            (3, "同名.pdf", [9]),
            (7, "复习.md", [None, None]),
        ]
        for page in pages
    ]
    items, names = review_material(hits)
    assert len(items) == len(hits)
    assert "同名.pdf（文档 #2） 第 5 页" in items[0]
    assert "同名.pdf（文档 #3） 第 9 页" in items[6]
    assert names == [
        "同名.pdf（文档 #2） · 第 1–2、4–5、8 页",
        "同名.pdf（文档 #3） · 第 9 页",
        "复习.md",
    ]
