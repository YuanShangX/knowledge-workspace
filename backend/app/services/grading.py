"""User-facing homework operations. All grading writes are separate from chat history."""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import HomeworkGradingItem as Item
from app.models import HomeworkSubmission as Job
from app.models import KnowledgePoint, WrongQuestion
from app.schemas.grading import ConfirmGrading, Correction
from app.services import knowledge
from app.services.owned import lock_library, owned


def summary(job: Job) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "subject": job.subject,
        "status": job.status,
        "file_count": len(job.files),
        "page_count": sum(f["pages"] for f in job.files),
        "processed_pages": job.processed_pages,
        "total_questions": job.total_questions,
        "wrong_count": job.wrong_count,
        "overall_comment": job.overall_comment,
        "created_at": job.created_at,
    }


def item_view(item: Item) -> dict:
    return {
        key: getattr(item, key)
        for key in (
            "id",
            "file_index",
            "page_no",
            "question_no",
            "judgment",
            "bbox",
            "confidence",
            "needs_review",
            "error_type",
            "short_comment",
            "detailed_explanation",
            "ocr_question_text",
            "student_answer_text",
            "reference_answer",
            "knowledge_point_id",
            "saved_to_wrong_book",
        )
    }


def items_for(job: Job):
    return (
        select(Item)
        .where(Item.user_id == job.user_id, Item.submission_id == job.id)
        .order_by(Item.id)
    )


async def detail(db: AsyncSession, uid: int, key: int):
    job = await owned(db, Job, key, uid)
    files = [{"name": f["name"], "pages": f["pages"], "kind": f["kind"]} for f in job.files]
    items = []
    if job.status == "completed":
        items = [item_view(i) for i in await db.scalars(items_for(job))]
    return {**summary(job), "files": files, "items": items}


async def retry(db: AsyncSession, uid: int, key: int):
    job = await owned(db, Job, key, uid, lock=True)
    if job.status != "failed":
        raise HTTPException(409, "仅失败的批改任务可以重试")
    job.status = "pending"
    job.overall_comment = None
    await db.commit()
    return summary(job)


async def completed(db: AsyncSession, uid: int, key: int):
    await lock_library(db, uid)
    job = await owned(db, Job, key, uid, lock=True)
    if job.status != "completed":
        raise HTTPException(409, "作业尚未完成批改")
    return job


async def correct(db: AsyncSession, uid: int, key: int, ident: int, data: Correction):
    job = await completed(db, uid, key)
    item = await owned(db, Item, ident, uid, lock=True)
    if item.submission_id != key:
        raise HTTPException(404, "题目不属于该作业")
    if item.saved_to_wrong_book:
        raise HTTPException(409, "题目已导入错题本，不能再修改批改结果")
    if data.knowledge_point_id:
        await owned(db, KnowledgePoint, data.knowledge_point_id, uid)
    before = item.judgment
    for field, value in data.model_dump().items():
        setattr(item, field, value)
    item.needs_review = False
    if item.judgment == "correct":
        item.error_type = None
    if before != item.judgment:
        job.wrong_count += int(item.judgment != "correct") - int(before != "correct")
        item.short_comment = "已人工修订判分"
    await db.commit()
    return item_view(item)


async def save_errors(db: AsyncSession, uid: int, key: int, data: ConfirmGrading):
    job = await completed(db, uid, key)
    wanted = set(data.item_ids)
    rows = list(await db.scalars(items_for(job).where(Item.id.in_(wanted)).with_for_update()))
    if len(rows) != len(wanted):
        raise HTTPException(404, "题目不存在或不属于本次作业")
    if any(item.judgment == "correct" for item in rows):
        raise HTTPException(422, "正确的题目不能加入错题本")
    if any(item.needs_review for item in rows):
        raise HTTPException(409, "请先复核低置信度题目，再确认导入")
    saved = []
    for item in rows:
        if item.saved_to_wrong_book:
            continue
        snapshot = {
            "source_type": "homework",
            "submission_id": key,
            "item_id": item.id,
            "file_index": item.file_index,
            "page_no": item.page_no,
            "question_no": item.question_no,
            "stem_md": item.ocr_question_text,
            "correct_answer": item.reference_answer,
            "explanation_md": item.detailed_explanation,
            "feedback": item.short_comment,
        }
        db.add(
            WrongQuestion(
                user_id=uid,
                knowledge_point_id=item.knowledge_point_id,
                question_snapshot=snapshot,
                user_wrong_answer=item.student_answer_text,
                error_type=item.error_type,
            )
        )
        # Homework has categorical judgments, not a numeric rubric. Only confirmed errors count.
        await knowledge.record(db, uid, item.knowledge_point_id, 0)
        item.saved_to_wrong_book = True
        saved.append(item.id)
    await db.commit()
    return {"saved": len(saved), "item_ids": saved}
