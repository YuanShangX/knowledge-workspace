import pymupdf
import pytest
from sqlalchemy import func, select

from app.core.settings import settings
from app.main import app
from app.models import Document, DocumentChunk
from app.rag.chunker import Page, split
from app.rag.indexer import claim, process
from app.rag.parser import inspect_pages, local_ocr
from tests.test_library_api import pdf_data, send, signup


def test_page_headings_and_scanned_ocr(tmp_path):
    pieces = split(
        [
            Page(1, "# 计算机\n## 并发\n" + "循环等待是必要条件之一。" * 200, "pdf"),
            Page(2, "补充材料。", "pdf"),
        ]
    )
    assert len(pieces) > 4 and pieces[-1].heading == "计算机 / 并发" and pieces[-1].page == 2
    assert all(p.page == 1 for p in pieces[:-1])
    with pymupdf.open() as original, pymupdf.open() as scanned:
        page = original.new_page(width=450, height=160)
        page.insert_text((20, 70), "Chapter 2 Computer Science", fontsize=24)
        dest = scanned.new_page(width=450, height=160)
        dest.insert_image(dest.rect, stream=page.get_pixmap(dpi=170).tobytes("png"))
        path = tmp_path / "scan.pdf"
        scanned.save(path)
    assert inspect_pages(path)[0][1]
    assert "computer" in local_ocr(path, 1).lower()


@pytest.mark.asyncio
@pytest.mark.skipif(
    not (settings().model_root / "bge-m3" / "model.onnx").exists(),
    reason="运行 scripts.prepare_models 后启用真实 BGE 集成测试",
)
async def test_index_retrieve_edit_and_remove(client, monkeypatch):
    cfg = settings()
    for name in ("embedding_url", "reranker_url", "mineru_token", "mineru_url"):
        monkeypatch.setattr(cfg, name, None)
    await signup(client)
    factory = app.state.test_factory
    docs = (
        await send(
            client,
            [
                (
                    "系统/讲义/并发.md",
                    "# 并发控制\n## 死锁预防\n通过破坏循环等待条件避免死锁。".encode(),
                ),
                ("英语.md", "如何阅读英语文章。".encode()),
                ("book.pdf", pdf_data()),
            ],
        )
    ).json()
    for _ in docs:
        job = await claim(factory)
        assert job and job.parse_status == "parsing"
        await process(factory, job)
    tree = (await client.get("/library")).json()
    assert all(d["parse_status"] == "ready" for d in tree["documents"]), tree
    search = {"query": "怎么预防死锁？"}
    result = (await client.post("/search", json=search)).json()
    assert result[0]["document_id"] == docs[0]["id"] and "循环等待" in result[0]["snippet"]
    folder = next(f for f in tree["folders"] if f["name"] == "系统")
    hits = (await client.post("/search", json={**search, "folder_id": folder["id"]})).json()
    assert hits and all(h["document_id"] == docs[0]["id"] for h in hits)
    pdf = (
        await client.post("/search", json={"query": "Hybrid Search", "document_id": docs[2]["id"]})
    ).json()
    assert pdf[0]["page_no"] == 2 and pdf[0]["file_name"] == "book.pdf"
    renamed = await client.patch(
        "/documents/" + str(docs[2]["id"]), json={"file_name": "新书名.pdf"}
    )
    assert renamed.status_code == 200
    async with factory() as db:
        chunks = list(
            await db.scalars(
                select(DocumentChunk).where(DocumentChunk.document_id == docs[2]["id"])
            )
        )
        assert chunks and all(
            c.chunk_metadata["file_name"] == "新书名.pdf" and "parser" in c.chunk_metadata
            for c in chunks
        )
    await client.patch("/documents/" + str(docs[0]["id"]), json={"is_indexed": False})
    assert (await client.post("/search", json={**search, "folder_id": folder["id"]})).json() == []
    note = (await client.post("/notes", json={"title": "考点", "content_md": "旧版"})).json()
    job = await claim(factory)
    await client.put(
        "/notes/" + str(note["id"]),
        json={"content_md": "这是修改后的专题", "expected_updated_at": note["updated_at"]},
    )
    await process(factory, job)
    job = await claim(factory)
    assert job.id == note["document_id"]
    await process(factory, job)
    async with factory() as db:
        assert (
            await db.scalar(
                select(DocumentChunk.content).where(DocumentChunk.document_id == job.id)
            )
            == "这是修改后的专题"
        )
        assert (
            await db.scalar(
                select(func.count())
                .select_from(DocumentChunk)
                .where(DocumentChunk.document_id == docs[0]["id"])
            )
            == 0
        )
        assert (await db.get(Document, job.id)).parse_status == "ready"
    await signup(client, "someone")
    assert (
        await client.post("/search", json={**search, "document_id": docs[2]["id"]})
    ).status_code == 404
    assert (await client.post("/search", json=search)).json() == []
