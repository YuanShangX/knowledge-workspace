import pytest

from app.ai import study_agent
from app.api import chat
from app.main import app
from app.models import Document
from tests.test_library_api import send, signup


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["folder", "document"])
async def test_history_preserves_deleted_scope_until_explicit_reselection(
    client, monkeypatch, kind
):
    await signup(client)
    folder = (await client.post("/folders", json={"name": "计算机"})).json()["id"]
    doc = (await send(client, [("讲义.md", b"# OS")], folder_id=folder)).json()[0]["id"]
    created = (await client.post("/chats", json={"title": "范围"})).json()
    assert not created["scope_lost"]
    endpoint = f"/chats/{created['id']}/stream"
    turns = []

    async def reply(turn, saver):
        turns.append(turn.request)
        yield "delta", "回答"

    monkeypatch.setattr(study_agent, "respond", reply)
    monkeypatch.setattr(chat, "session_factory", lambda: app.state.test_factory)
    monkeypatch.setattr(app.state, "checkpoints", None, raising=False)

    async def ask(mode="rag", **scope):
        return await client.post(endpoint, json={"question": "继续", "mode": mode, **scope})

    if kind == "document":
        assert (await ask(document_id=doc)).status_code == 409
        async with app.state.test_factory() as db:
            item = await db.get(Document, doc)
            item.parse_status = "ready"
            await db.commit()
    field = f"{kind}_id"
    key = folder if kind == "folder" else doc
    assert "event: done" in (await ask(**{field: key})).text
    assert "event: done" in (await ask("general")).text
    saved = (await client.get("/chats")).json()[0]
    assert saved["default_mode"] == "general" and saved["scope_" + field] == key
    assert not saved["scope_lost"]
    assert (await client.delete(f"/folders/{folder}")).status_code == 204
    lost = (await client.get("/chats")).json()[0]
    assert lost["scope_lost"] and lost["scope_" + field] is None
    assert (await ask()).status_code == 409
    assert (await ask(**{field: key})).status_code == 404
    assert len(turns) == 2
    assert "event: done" in (await ask(all_library=True)).text
    assert not (await client.get("/chats")).json()[0]["scope_lost"]
    assert len((await client.get(f"/chats/{created['id']}/messages")).json()) == 6


def test_backfill_preserves_prior_scope_and_history_order(blank_database):
    from pathlib import Path

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    assert blank_database.db_name.startswith("kw_test_")
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["configure_logger"] = False
    engine = create_engine(blank_database.url())
    try:
        with engine.begin() as conn:
            config.attributes["connection"] = conn
            command.upgrade(config, "0009")
            uid = conn.exec_driver_sql(
                "INSERT INTO users(username,password_hash) VALUES ('student','test') RETURNING id"
            ).scalar_one()
            folder = conn.exec_driver_sql(
                "INSERT INTO folders(user_id,name) VALUES (%s,'数学') RETURNING id", (uid,)
            ).scalar_one()
            conn.exec_driver_sql(
                "INSERT INTO chat_sessions(user_id,title,thread_id,scope_folder_id) VALUES "
                "(%s,'单目录','chat:one',%s), (%s,'全库','chat:all',NULL)",
                (uid, folder, uid),
            )
            old = conn.exec_driver_sql("SELECT updated_at FROM chat_sessions ORDER BY id").all()
            command.upgrade(config, "head")
            assert (
                old
                == conn.exec_driver_sql("SELECT updated_at FROM chat_sessions ORDER BY id").all()
            )
            assert conn.exec_driver_sql(
                "SELECT scope_limited FROM chat_sessions ORDER BY id"
            ).scalars().all() == [True, False]
            conn.exec_driver_sql("DELETE FROM folders WHERE id=%s", (folder,))
            limited = conn.exec_driver_sql(
                "SELECT scope_limited,scope_folder_id,updated_at FROM chat_sessions "
                "WHERE thread_id='chat:one'"
            ).one()
            assert limited.scope_limited and limited.scope_folder_id is None
            assert limited.updated_at > old[0].updated_at
            command.downgrade(config, "0009")
            assert conn.exec_driver_sql("SELECT count(*) FROM chat_sessions").scalar_one() == 2
    finally:
        engine.dispose()
