"""Model errors must remain actionable without leaking provider responses or replaying tools."""

import json

import httpx
import pytest
from fastapi import HTTPException
from langchain_core import exceptions as errors
from pydantic import SecretStr

from app.ai import llm, study_agent
from app.api import chat
from app.core.dates import today
from app.core.settings import settings
from app.main import app
from tests.test_library_api import signup


@pytest.mark.parametrize(
    ("problem", "status", "text"),
    [
        (errors.ModelAuthenticationError, 503, "鉴权"),
        (errors.ModelPermissionDeniedError, 503, "权限"),
        (errors.ModelRateLimitError, 429, "额度"),
        (errors.ModelNotFoundError, 503, "模型名称"),
        (errors.ContextOverflowError, 422, "上下文"),
        (errors.ModelInvalidRequestError, 422, "输入"),
        (errors.ModelAPIError, 502, "稍后重试"),
        (httpx.ReadTimeout, 504, "超时"),
        (errors.ModelConnectionError, 503, "连接"),
        (errors.IncompleteStreamError, 502, "中断"),
    ],
)
def test_provider_error_sanitized(problem, status, text, caplog):
    error = llm.model_failure(problem("private upstream payload"))
    assert error.status_code == status and text in error.detail
    assert "private upstream payload" not in error.detail + caplog.text


@pytest.mark.asyncio
async def test_provider_errors_do_not_leak_or_log_out(client, monkeypatch):
    await signup(client)
    cfg = settings()
    monkeypatch.setattr(cfg, "llm_api_key", SecretStr("test-only"))
    monkeypatch.setattr(cfg, "llm_base_url", "https://example.invalid/v1")
    monkeypatch.setattr(cfg, "llm_model", "test-only")
    with pytest.raises(HTTPException) as raised:
        async with llm.model() as model:
            assert model.require_finish_signal is True
            raise errors.ModelAuthenticationError("invalid provider credential")
    assert raised.value.status_code == 503 and "credential" not in raised.value.detail
    assert (await client.get("/auth/me")).status_code == 200


@pytest.mark.asyncio
async def test_stream_failure_preserves_real_tool_link_without_replaying_action(
    client, monkeypatch
):
    await signup(client)
    key = (await client.post("/chats", json={"title": "工具执行后断流"})).json()["id"]

    async def interrupted(turn, saver):
        tool = next(t for t in study_agent.available_tools(turn) if t.name == "create_task")
        await tool.ainvoke({"title": "今日作业", "scheduled_date": today().isoformat()})
        yield "delta", "partial"
        raise llm.model_failure(errors.IncompleteStreamError("private upstream payload"))

    monkeypatch.setattr(study_agent, "respond", interrupted)
    monkeypatch.setattr(chat, "session_factory", lambda: app.state.test_factory)
    monkeypatch.setattr(app.state, "checkpoints", None, raising=False)
    response = await client.post(
        f"/chats/{key}/stream", json={"mode": "general", "question": "创建今日待办"}
    )
    assert "event: error" in response.text and "event: done" not in response.text
    assert "private upstream payload" not in response.text
    assert (await client.get(f"/chats/{key}/messages")).json() == []
    tasks = (await client.get("/tasks")).json()
    assert len(tasks) == 1 and tasks[0]["title"] == "今日作业"
    trace = json.loads(response.text.split("event: tools\ndata: ")[1].split("\n\n")[0])
    assert trace[0]["status"] == "done" and trace[0]["link"]["id"] == tasks[0]["id"]
