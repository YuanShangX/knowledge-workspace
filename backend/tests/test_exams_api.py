import json
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.ai.study_agent import available_tools
from app.ai.tools.base import Turn
from app.main import app
from app.schemas.chat import Ask
from app.schemas.exams import Exam, Link, Program
from app.services import exams
from scripts.import_exams import DEFAULT_DIR, import_catalogue, read_catalogue
from tests.test_library_api import signup

pytestmark = pytest.mark.asyncio


async def test_catalogue_upsert_and_filters(client, monkeypatch):
    assert (await client.get("/exams")).status_code == 401
    await signup(client)
    assert (await client.get("/exams")).json()["items"] == []
    async with app.state.test_factory.begin() as db:
        assert await import_catalogue(db) == tuple(map(len, read_catalogue()))
        assert await import_catalogue(db) == (0, 0)
    monkeypatch.setattr(exams, "today", lambda: date(2026, 12, 26))
    items = (await client.get("/exams")).json()["items"]
    assert len(items) >= 7
    ncre = next(i for i in items if i["exam_code"] == "ncre")
    assert ncre["days_until"] == (date(2027, 3, 27) - date(2026, 12, 26)).days
    assert ncre["timeline"][0]["state"] == "current"
    assert ncre["timeline"][-1]["state"] == "unknown"
    previous = (await client.get("/exams", params={"query": "考研"})).json()["items"][0]
    assert previous["days_until"] is previous["next_exam_date"] is None
    assert previous["timeline"][2]["state"] == "past"
    assert (await client.get("/exams", params={"query": "%"})).json()["items"] == []
    assert (await client.get("/exams/schools?size=0")).status_code == 422
    params = {"school": "杭州电子", "major": "085404"}
    rows = (await client.get("/exams/schools", params=params)).json()
    assert rows["total"] >= 3
    assert rows["items"][0]["major_code"] == "085404"
    assert rows["items"][0]["min_admit_score"] is None
    assert float(rows["items"][1]["min_admit_score"]) == 283
    assert (await client.get("/exams/schools", params={**params, "year": 2025})).json()[
        "total"
    ] == 1
    assert (await client.get("/exams/schools", params={**params, "size": 1, "page": 2})).json()[
        "items"
    ] == [rows["items"][1]]
    assert (await client.get("/exams/schools", params={"school": "%"})).json()["total"] == 0


async def test_bad_or_duplicate_facts_are_rejected(client, tmp_path):
    original = json.loads((DEFAULT_DIR / "exams.json").read_text("utf-8"))[0]
    (tmp_path / "exams.json").write_text(json.dumps([original, original]), "utf-8")
    with pytest.raises(ValueError, match="重复"):
        read_catalogue(tmp_path)
    for url in [
        "https://school.edu.cn.example.org",
        "javascript:alert(1)",
        "https://user:pwd@school.edu.cn",
    ]:
        with pytest.raises(ValidationError):
            Link(label="来源", url=url)
    with pytest.raises(ValidationError):
        Program(major_name="专业", avg_admit_score=200, min_admit_score=260)
    with pytest.raises(ValidationError):
        Exam(**{**original, "timeline": original["timeline"][::-1]})
    with pytest.raises(ValidationError):
        Exam(**{**original, "unexpected": 1})


async def test_stale_import_and_exact_dates(client, tmp_path, monkeypatch):
    await signup(client)
    source = tmp_path / "exams.json"
    item = json.loads((DEFAULT_DIR / "exams.json").read_text("utf-8"))[0]
    source.write_text(json.dumps([item]), "utf-8")
    async with app.state.test_factory.begin() as db:
        assert await import_catalogue(db, tmp_path) == (1, 0)
        item["description"] = "旧公告"
        item["checked_on"] = (
            date.fromisoformat(item["checked_on"]) - timedelta(days=1)
        ).isoformat()
        source.write_text(json.dumps([item]), "utf-8")
        assert await import_catalogue(db, tmp_path) == (0, 0)
    monkeypatch.setattr(exams, "today", lambda: date.fromisoformat(item["timeline"][2]["start"]))
    row = (await client.get("/exams")).json()["items"][0]
    assert row["days_until"] == 0 and row["description"] != "旧公告"
    assert row["timeline"][2]["state"] == "current"


async def test_official_tools_in_general_chat(client):
    uid = await signup(client)
    async with app.state.test_factory.begin() as db:
        await import_catalogue(db)
    turn = Turn(
        uid, Ask(mode="general", question="杭州电子科技大学"), app.state.test_factory, "exams"
    )
    tools = {t.name: t for t in available_tools(turn)}
    reply = json.loads(
        await tools["get_school_info"].ainvoke(
            {"school": "杭州电子科技大学", "major": "081200", "year": 2026}
        )
    )
    assert reply["items"][0]["source_url"].startswith("https://grs.hdu.edu.cn/")
    assert reply["items"][0]["enroll_count"] == 132
    info = json.loads(await tools["get_exam_info"].ainvoke({"query": "教资"}))
    assert info["items"][0]["official_links"]
    assert len(turn.trace) == 2 and all(t["status"] == "done" for t in turn.trace)
