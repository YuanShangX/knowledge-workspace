import json
from io import BytesIO

import docx
import pymupdf
import pytest

from app.core.settings import settings

pytestmark = pytest.mark.asyncio


async def signup(client, name="tester"):
    res = await client.post("/auth/register", json={"username": name, "password": "test-password"})
    assert res.status_code == 201
    return res.json()["id"]


async def send(client, files, **data):
    return await client.post(
        "/documents",
        files=[("files", (path.split("/")[-1], body)) for path, body in files],
        data={"paths": json.dumps([p for p, _ in files]), **data},
    )


def pdf_data():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((50, 100), "Knowledge Retrieval, chapter 1")
        pdf.set_toc([[1, "Intro", 1]])
        pdf.new_page().insert_text(
            (50, 100), "Chapter 2. Hybrid Search with semantic and lexical retrieval."
        )
        return pdf.tobytes()


def docx_data():
    file = BytesIO()
    d = docx.Document()
    d.add_heading("第一章 检索", level=1)
    d.add_paragraph("关键词匹配是一种检索方式。")
    d.save(file)
    return file.getvalue()


async def test_folder_import_move_toggle_and_cascade(client, tmp_path):
    uid = await signup(client)
    new = (await client.post("/folders", json={"name": "大学"})).json()["id"]
    uploaded = await send(
        client,
        [
            ("专业课/教材/教材.pdf", pdf_data()),
            ("专业课/课程.docx", docx_data()),
            ("目录.md", b"hello"),
        ],
        folder_id=new,
        is_indexed=False,
    )
    assert uploaded.status_code == 201, uploaded.text
    pdf, word, md = uploaded.json()
    assert pdf["page_count"] == 2 and not pdf["is_indexed"] and "storage_path" not in pdf
    tree = (await client.get("/library", params={"q": "教材"})).json()
    assert len(tree["folders"]) == 3 and tree["documents"] == [pdf]
    assert (
        await client.patch(f"/folders/{new}", json={"parent_id": pdf["folder_id"]})
    ).status_code == 409
    assert (await client.patch(f"/folders/{new}", json={"name": "课程"})).json()["name"] == "课程"
    assert (
        await client.patch("/folders/" + str(word["folder_id"]), json={"parent_id": None})
    ).json()["parent_id"] is None
    assert (await client.delete("/folders/" + str(new))).status_code == 204
    assert (await client.get("/documents/" + str(md["id"]) + "/file")).status_code == 404
    key = "/documents/" + str(pdf["id"])
    assert (await client.patch(key, json={"file_name": "abc.md"})).status_code == 422
    data = (
        await client.patch(
            key, json={"file_name": "abc.pdf", "folder_id": word["folder_id"], "is_indexed": True}
        )
    ).json()
    assert data["is_indexed"] and data["folder_id"] == word["folder_id"]
    assert (await client.get(key + "/file")).content.startswith(b"%PDF")
    assert (await client.delete("/folders/" + str(word["folder_id"]))).status_code == 204
    assert (await client.get("/library")).json() == {"folders": [], "documents": []}
    assert not [p for p in (tmp_path / str(uid)).rglob("*") if p.is_file()]


async def test_invalid_upload_rollback_and_duplicates(client, tmp_path, monkeypatch):
    await signup(client)
    for path, status in [
        ("../x.md", 422),
        ("a.exe", 415),
        ("bad.pdf", 422),
        ("bad.docx", 422),
        ("sub//x.md", 422),
    ]:
        response = await send(client, [("good/a.md", b"hello"), (path, b"invalid")])
        assert response.status_code == status
    monkeypatch.setattr(settings(), "file_limit_mb", 1)
    assert (await send(client, [("x.md", b"x" * 1048577)])).status_code == 413
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    assert (await client.get("/library")).json() == {"folders": [], "documents": []}
    first, second = (
        await send(client, [("a.md", b"one"), ("a.md", b"two")], is_indexed=False)
    ).json()
    assert first["file_name"] == "a.md" and second["file_name"] == "a (2).md"
    assert (
        await client.patch("/documents/" + str(second["id"]), json={"file_name": "a.md"})
    ).status_code == 409
    assert (await client.delete("/documents/" + str(first["id"]))).status_code == 204
    assert (await client.get("/documents/" + str(second["id"]) + "/file")).content == b"two"


async def test_user_isolation(client):
    await signup(client)
    data = (await send(client, [("私人/秘密.md", b"private")], is_indexed=False)).json()[0]
    await signup(client, "second")
    assert (await client.get("/library")).json() == {"folders": [], "documents": []}
    url = "/documents/" + str(data["id"])
    assert (await client.get(url + "/file")).status_code == 404
    assert (await client.patch(url, json={"is_indexed": True})).status_code == 404
    assert (await client.delete(url)).status_code == 404
    assert (
        await client.post("/folders", json={"parent_id": data["folder_id"], "name": "child"})
    ).status_code == 404
    assert (await client.delete("/folders/" + str(data["folder_id"]))).status_code == 404
