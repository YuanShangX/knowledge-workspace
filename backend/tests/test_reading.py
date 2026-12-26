import shutil

import pymupdf
import pytest

from tests.test_library_api import docx_data, pdf_data, send, signup

pytestmark = pytest.mark.asyncio


async def test_note_update_and_stale_revision(client, tmp_path):
    await signup(client)
    folder = (await client.post("/folders", json={"name": "课堂"})).json()["id"]
    note = (await client.post("/notes", json={"title": "新笔记", "folder_id": folder})).json()
    url = "/notes/" + str(note["id"])
    doc = "/documents/" + str(note["document_id"])
    assert (await client.get("/library")).json()["documents"][0]["note_id"] == note["id"]
    data = {"content_md": "# 公式\n\n$E=mc^2$", "expected_updated_at": note["updated_at"]}
    changed = await client.put(url, json=data)
    assert changed.json()["updated_at"] != note["updated_at"]
    assert (await client.put(url, json={**data, "content_md": "过期"})).status_code == 409
    assert (await client.get(doc + "/file")).content.decode() == data["content_md"]
    assert len(list(tmp_path.rglob("*.md"))) == 1
    assert (
        await client.patch(doc, json={"file_name": "课程.md", "folder_id": None})
    ).status_code == 200
    assert (await client.get(url)).json()["title"] == "课程"
    assert (await client.get("/notes", params={"folder_id": folder})).json() == []
    assert (await client.delete(doc)).status_code == 204
    assert (await client.get(url)).status_code == 404
    assert not list(tmp_path.rglob("*.md"))


async def test_highlight_validation_and_note_privacy(client):
    await signup(client)
    note = (await client.post("/notes", json={"title": "私密"})).json()
    doc = (await send(client, [("book.pdf", pdf_data())], is_indexed=False)).json()[0]
    base = "/documents/" + str(doc["id"])
    assert (await client.get(base + "/preview")).content.startswith(b"%PDF")
    url = base + "/highlights"
    data = {"page_no": 1, "selected_text": "Retrieval", "rects": [[0.1, 0.2, 0.3, 0.4]]}
    for bad in [
        {"page_no": 4},
        {"rects": [[1, 0, 0, 1]]},
        {"rects": [[0, 0, 1, 2]]},
        {"rects": []},
    ]:
        assert (await client.post(url, json={**data, **bad})).status_code == 422
    first = (await client.post(url, json=data)).json()
    assert (await client.get(url)).json() == [first]
    assert (await client.delete("/highlights/" + str(first["id"]))).status_code == 204
    another = (await client.post(url, json=data)).json()
    await signup(client, "other")
    assert (await client.get("/notes/" + str(note["id"]))).status_code == 404
    assert (await client.get(url)).status_code == 404
    assert (await client.get(base + "/preview")).status_code == 404
    assert (await client.delete("/highlights/" + str(another["id"]))).status_code == 404


@pytest.mark.skipif(not shutil.which("soffice"), reason="需要本机 LibreOffice")
async def test_docx_preview_conversion(client):
    await signup(client)
    doc = (await send(client, [("课程.docx", docx_data())], is_indexed=False)).json()[0]
    result = await client.get("/documents/" + str(doc["id"]) + "/preview")
    assert result.status_code == 200, result.text[:100]
    with pymupdf.open(stream=result.content, filetype="pdf") as pdf:
        assert pdf.page_count == 1 and "检索" in pdf[0].get_text()
    assert (await client.get("/library")).json()["documents"][0]["page_count"] == 1


async def test_export_requires_current_revision_and_ownership(client, monkeypatch):
    await signup(client)
    note = (await client.post("/notes", json={"title": "独立资料", "content_md": "正文"})).json()
    key = "/notes/" + str(note["id"])
    version = {"expected_updated_at": note["updated_at"]}
    changed = (await client.put(key, json={**version, "content_md": "更新后的正文"})).json()
    url = key + "/pdf"
    assert (await client.post(url, json=version)).status_code == 409
    assert (await client.post(url, json={})).status_code == 422
    current = {"expected_updated_at": changed["updated_at"]}
    monkeypatch.setattr("app.services.note_pdf.shutil.which", lambda _: None)
    assert (await client.post(url, json=current)).status_code == 503
    await signup(client, "another")
    assert (await client.post(url, json=current)).status_code == 404


async def test_note_pdf_text_layout_math_and_pagination(client):
    await signup(client)
    body = (
        "# 复习小结\n\n## 核心原理\n\n$E=mc^2$\n\n"
        + "|项目|描述|\n|---|---|\n"
        + "".join(f"|第 {i} 项|连续分页校验|\n" for i in range(100))
        + "\n~~~python\n"
        + "A" * 400
        + "END_OF_CODE\n~~~\n\n**末尾检查**"
    )
    note = (await client.post("/notes", json={"title": "复习小结", "content_md": body})).json()
    result = await client.post(
        f"/notes/{note['id']}/pdf", json={"expected_updated_at": note["updated_at"]}
    )
    assert result.status_code == 200, result.content[:160]
    assert result.headers["content-type"] == "application/pdf"
    assert "attachment" in result.headers["content-disposition"]
    with pymupdf.open(stream=result.content, filetype="pdf") as pdf:
        assert 3 <= pdf.page_count <= 10
        text = "".join(page.get_text() for page in pdf)
        assert text.count("复习小结") == 1
        assert text.count("连续分页校验") == 100
        assert "末尾检查" in text and "核心原理" in text
        assert "END_OF_CODE" in "".join(text.split())
        assert any("KaTeX" in font[3] for font in pdf[0].get_fonts())
        for page in pdf:
            assert abs(page.rect.width - 595) < 2 and abs(page.rect.height - 842) < 2
            assert all(
                0 <= word[0] <= word[2] <= page.rect.width + 1 for word in page.get_text("words")
            )
