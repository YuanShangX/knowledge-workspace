"""Shared bounded JSON generation loop for quiz and planning workflows."""

from collections.abc import Awaitable, Callable
from typing import TypedDict, TypeVar

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from app.ai import llm

T = TypeVar("T", bound=BaseModel)


class Generation(TypedDict, total=False):
    prompt: str
    raw: str
    attempt: int
    correction: str
    checked: dict
    result: dict


async def generate_checked(
    name: str,
    schema: type[T],
    prepare: Callable[[], Awaitable[str]],
    validate: Callable[[T], None],
    persist: Callable[[T], Awaitable[dict]],
) -> dict:
    async def context(state: Generation):
        return {"prompt": await prepare()}

    async def generate(state: Generation):
        raw = await llm.request_json(state["prompt"] + state.get("correction", ""), schema)
        return {"raw": raw, "attempt": state["attempt"] + 1}

    def check(state: Generation):
        try:
            parsed = llm.validated(state["raw"], schema)
            validate(parsed)
        except ValueError as exc:
            if state["attempt"] >= 3:
                raise HTTPException(502, "模型输出未通过自检，本次未保存，请重试") from exc
            return {"correction": "\n上次回答未通过自检，请修正并完整重答。" + str(exc)[:600]}
        return {"checked": parsed.model_dump(mode="json")}

    async def write(state: Generation):
        return {"result": await persist(schema.model_validate(state["checked"]))}

    graph = StateGraph(Generation)
    graph.add_node("context", context)
    graph.add_node("generate", generate)
    graph.add_node("validate", check)
    graph.add_node("persist", write)
    graph.add_edge(START, "context")
    graph.add_edge("context", "generate")
    graph.add_edge("generate", "validate")
    graph.add_conditional_edges(
        "validate", lambda s: "persist" if "checked" in s else "generate", ["persist", "generate"]
    )
    graph.add_edge("persist", END)
    result = await graph.compile(name=name).ainvoke({"attempt": 0})
    return result["result"]
