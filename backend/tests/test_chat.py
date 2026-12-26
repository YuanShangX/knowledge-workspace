import pytest

from tests.test_library_api import signup


@pytest.mark.asyncio
async def test_chat_ownership_and_validation(client):
    await signup(client)
    chat = await client.post("/chats", json={"title": "会话一"})
    assert chat.status_code == 201 and "thread_id" not in chat.text
    url = "/chats/" + str(chat.json()["id"])
    assert (await client.patch(url, json={"title": "新的对话"})).json()["title"] == "新的对话"
    assert (await client.get(url + "/messages")).json() == []
    for data in [
        {"mode": "general", "document_id": 1},
        {"mode": "general", "all_library": True},
        {"mode": "rag", "all_library": True, "folder_id": 1},
        {"mode": "rag", "document_id": 1, "folder_id": 2},
        {"mode": "general", "image": "bad"},
    ]:
        assert (
            await client.post(url + "/stream", json={"question": "你好", **data})
        ).status_code == 422
    await signup(client, "newstudent")
    assert (await client.get("/chats")).json() == []
    assert (await client.get(url + "/messages")).status_code == 404
    assert (await client.patch(url, json={"title": "不能改名"})).status_code == 404
    assert (await client.get(url + "/images/1")).status_code == 404
    assert (
        await client.post(url + "/stream", json={"question": "你好", "mode": "general"})
    ).status_code == 404
