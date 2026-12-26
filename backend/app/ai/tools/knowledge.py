from pydantic import PositiveInt

from app.schemas.library import Mutation
from app.services.knowledge import points, review

from .base import Turn
from .library import Empty


class ReviewPoint(Mutation):
    knowledge_point_id: PositiveInt


def knowledge_tools(turn: Turn):
    async def get(db, data):
        rows = await points(db, turn.uid)
        fields = (
            "id",
            "name",
            "subject",
            "parent_id",
            "mastery_score",
            "practice_count",
            "wrong_count",
            "last_studied_at",
            "last_reviewed_at",
        )
        return [{k: p[k] for k in fields} for p in rows]

    async def mark(db, data):
        return await review(db, turn.uid, data.knowledge_point_id)

    return [
        turn.tool(
            "get_knowledge_state",
            "查询学生的知识点、掌握度、错题数和学习情况。",
            Empty,
            get,
            general=True,
        ),
        turn.tool(
            "update_knowledge_state",
            "学生明确表示已复习某知识点时记录复习时间，不能修改分数。",
            ReviewPoint,
            mark,
            general=True,
        ),
    ]
