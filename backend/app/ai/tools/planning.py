from pydantic import PositiveInt

from app.ai.graphs import plan_graph
from app.schemas.library import Mutation
from app.schemas.planning import BuildPlan, EditTask, NewTask, StartFocus, TaskFilter
from app.services import focus, tasks

from .base import Turn
from .library import Empty


class TaskKey(Mutation):
    task_id: PositiveInt


def planning_tools(turn: Turn):
    uid = turn.uid

    async def create_plan(db, data):
        return await plan_graph.generate(db, uid, turn.scoped(data))

    async def create_task(db, data):
        return await tasks.create(db, uid, data, by="agent")

    async def list_tasks(db, data):
        return await tasks.listing(db, uid, data)

    async def complete(db, data):
        return await tasks.edit(db, uid, data.task_id, EditTask(status="done"))

    async def start(db, data):
        return await focus.start(db, uid, data)

    async def record(db, data):
        return await focus.record(db, uid)

    return [
        turn.tool(
            "create_study_plan",
            "以当前资料生成日、周或阶段计划并拆成真实待办。用户明确要求时才创建或替换。",
            BuildPlan,
            create_plan,
        ),
        turn.tool(
            "create_task",
            "仅在学生明确要求时，为指定日期创建待办，使用 YYYY-MM-DD。",
            NewTask,
            create_task,
            general=True,
        ),
        turn.tool("list_tasks", "按日期或状态查询个人待办。", TaskFilter, list_tasks, general=True),
        turn.tool(
            "complete_task",
            "学生明确表示已完成时，按真实任务编号标记完成。",
            TaskKey,
            complete,
            general=True,
        ),
        turn.tool(
            "start_focus_timer",
            "用户要求开始计时时启动 25 或 50 分钟番茄钟，可指定待办编号。",
            StartFocus,
            start,
            general=True,
        ),
        turn.tool(
            "get_study_record",
            "查看当前计时、今日和本周学习时长、番茄次数及待办完成率。",
            Empty,
            record,
            general=True,
        ),
    ]
