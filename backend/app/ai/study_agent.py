"""A study turn is isolated by account, chat, mode and selected source scope."""

import json

from fastapi import HTTPException

from app.ai.llm import model, text_content
from app.ai.middlewares import middlewares
from app.ai.tools.base import Turn
from app.ai.tools.exams import exam_tools
from app.ai.tools.grading import grading_tools
from app.ai.tools.knowledge import knowledge_tools
from app.ai.tools.library import library_tools
from app.ai.tools.planning import planning_tools
from app.ai.tools.practice import practice_tools
from app.ai.tools.reviews import review_tools
from app.models import UserProfile
from app.rag.retriever import read_document
from app.schemas.auth import Profile
from app.services.learning import ability


def available_tools(turn: Turn):
    return (
        library_tools(turn)
        + review_tools(turn)
        + knowledge_tools(turn)
        + practice_tools(turn)
        + grading_tools(turn)
        + planning_tools(turn)
        + exam_tools(turn)
    )


async def load_profile(turn: Turn):
    async with turn.factory() as db:
        row = await db.get(UserProfile, turn.uid)
        turn.profile = Profile.model_validate(row).model_dump(mode="json") if row else {}
        turn.profile["current_state"] = await ability(db, turn.uid)
        if row and row.stage_report:
            turn.profile["previous_assessment"] = {
                key: row.stage_report[key]
                for key in ("generated_at", "summary", "limitations")
                if key in row.stage_report
            }


async def respond(turn: Turn, saver):
    from langchain.agents import create_agent
    from langchain_core.messages import AIMessageChunk, HumanMessage

    ask = turn.request
    await load_profile(turn)
    tools = available_tools(turn)
    prompt = ask.question
    if ask.selection:
        prompt += "\n\n用户划选的原文：\n" + ask.selection
    if ask.mode == "rag":
        yield "status", "正在检索学习资料"
        if ask.reading_id and ask.page_no:
            async with turn.factory() as db:
                try:
                    await turn.check_doc(db, ask.reading_id)
                except HTTPException:
                    pass
                else:
                    page = await read_document(db, turn.uid, ask.reading_id, ask.page_no, limit=2)
                    turn.cite(page)
        search = next(t for t in tools if t.name == "search_knowledge")
        await search.ainvoke({"query": (ask.question + " " + (ask.selection or ""))[:1000]})
        yield "tools", list(turn.trace)
        if turn.trace[-1]["status"] == "error":
            raise HTTPException(503, "资料检索异常，请检查索引服务或切换到通用模式")
        prompt += "\n\n本轮检索证据，按顺序从 1 编号。无关内容不引用。\n" + json.dumps(
            turn.citations[:7], ensure_ascii=False
        )
    content = [{"type": "text", "text": prompt}]
    if ask.image:
        content.append({"type": "image_url", "image_url": {"url": ask.image}})
    yield "status", "正在组织回答"
    async with model(bool(ask.image)) as llm:
        agent = create_agent(
            llm, tools=tools, middleware=middlewares(turn, llm), checkpointer=saver, name="study"
        )
        config = {"configurable": {"thread_id": turn.thread}, "recursion_limit": 32}
        trace_len = len(turn.trace)
        async for kind, event in agent.astream(
            {"messages": [HumanMessage(content=content)]},
            config=config,
            stream_mode=["messages", "updates"],
        ):
            if kind == "messages":
                message, meta = event
                if isinstance(message, AIMessageChunk) and meta.get("langgraph_node") == "model":
                    delta = text_content(message.content)
                    if delta:
                        yield "delta", delta
            if len(turn.trace) != trace_len:
                trace_len = len(turn.trace)
                yield "tools", list(turn.trace)
    if turn.trace:
        yield "tools", turn.trace
    if ask.mode == "rag":
        yield "citations", turn.citations[:10]
