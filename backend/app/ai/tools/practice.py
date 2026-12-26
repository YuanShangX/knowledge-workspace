from app.ai.graphs.quiz_graph import quiz
from app.rag.indexer import notify
from app.schemas.practice import Generate, SaveQuestions, WrongFilter, WrongSummary
from app.services import practice, wrong_book

from .base import Turn


def practice_tools(turn: Turn):
    uid = turn.uid

    async def generate(db, data):
        return await quiz(db, uid, turn.scoped(data))

    async def save(db, data):
        return await practice.save(db, uid, data)

    async def listing(db, data):
        return await wrong_book.listing(db, uid, data)

    async def summarize(db, data):
        note = await wrong_book.summarize(db, uid, data)
        await notify()
        return {"id": note.id, "title": note.title}

    return [
        turn.tool(
            "generate_questions",
            "根据当前资料和知识点生成并自动保存练习或试卷。请学生到练习中心作答，无需再次保存。",
            Generate,
            generate,
        ),
        turn.tool(
            "save_questions",
            "仅当用户要求把已提供的完整题目和答案保存到个人题库时使用。",
            SaveQuestions,
            save,
            general=True,
        ),
        turn.tool(
            "list_wrong_questions",
            "按时间、错因、掌握情况或知识点查询错题。",
            WrongFilter,
            listing,
            general=True,
        ),
        turn.tool(
            "summarize_wrong_questions",
            "按筛选条件归纳错题，并写入 Markdown 错题笔记。",
            WrongSummary,
            summarize,
            general=True,
        ),
    ]
