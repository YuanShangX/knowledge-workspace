from app.schemas.exams import ExamFilter, SchoolFilter
from app.services import exams

from .base import Turn


def exam_tools(turn: Turn):
    async def schedule(db, data):
        return await exams.exams(db, data)

    async def colleges(db, data):
        return await exams.schools(db, data)

    return [
        turn.tool(
            "get_exam_info",
            "按名称或简称查询官方考试节点、科目、倒计时和出处。区分地区、年度和批次，不得按旧日期推算。",
            ExamFilter,
            schedule,
            general=True,
        ),
        turn.tool(
            "get_school_info",
            "查询考研院校专业目录、拟招或实录、报录口径、复试线、最低分与平均分。须附对应官方来源，空值说“暂无官方公开数据”，无匹配说明未收录，禁止编造。",
            SchoolFilter,
            colleges,
            general=True,
        ),
    ]
