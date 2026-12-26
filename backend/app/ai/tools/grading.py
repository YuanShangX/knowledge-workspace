import re

from fastapi import HTTPException
from pydantic import PositiveInt

from app.schemas.grading import ConfirmGrading
from app.schemas.library import Mutation
from app.services import grading, grading_queue

from .base import Turn


class Submission(Mutation):
    submission_id: PositiveInt


class Import(Submission, ConfirmGrading):
    pass


def grading_tools(turn: Turn):
    async def grade(db, data):
        result = await grading.detail(db, turn.uid, data.submission_id)
        if result["status"] == "failed":
            result = await grading.retry(db, turn.uid, data.submission_id)
        if result["status"] == "pending":
            grading_queue.notify()
        return result

    async def save(db, data):
        confirm = re.fullmatch(
            r"(?:我)?确认(?:将|把|导入)作业(?:批次)?[#＃]?([0-9]+)的(?:全部)?错题(?:导入错题本|加入错题本)?[。！!]?",
            re.sub(r"\s+", "", turn.request.question),
        )
        if not confirm or int(confirm.group(1)) != data.submission_id:
            raise HTTPException(
                409,
                f"需要用户确认。请在作业批改页核对并导入，或输入“确认导入作业 #{data.submission_id} 的错题”。",
            )
        return await grading.save_errors(db, turn.uid, data.submission_id, data)

    return [
        turn.tool(
            "grade_homework",
            "按编号查询已上传作业的独立批改任务，失败时重启。批改只读取原作业。",
            Submission,
            grade,
            general=True,
        ),
        turn.tool(
            "save_grading_to_wrong_book",
            "仅在当前用户明确确认指定批次时将已复核的失分题导入错题本，不能导入正确题。",
            Import,
            save,
            general=True,
        ),
    ]
