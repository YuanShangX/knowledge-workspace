"""Question bank, paper assembly, and answer-free views for practice."""

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ExamPaper, KnowledgePoint, Question, QuestionAttempt
from app.schemas.practice import SaveQuestions
from app.services.owned import owned


def public(q: Question) -> dict:
    return {
        "id": q.id,
        "knowledge_point_id": q.knowledge_point_id,
        "question_type": q.question_type,
        "difficulty": q.difficulty,
        "stem_md": q.stem_md,
        "options": q.options,
        "source_type": q.source_type,
        "created_at": q.created_at,
    }


def snapshot(q: Question) -> dict:
    return {
        **{k: v for k, v in public(q).items() if k != "created_at"},
        "correct_answer": q.correct_answer,
        "explanation_md": q.explanation_md,
    }


def result(q: Question, attempt: QuestionAttempt) -> dict:
    return {
        "id": attempt.id,
        "answer": attempt.user_answer,
        "is_correct": attempt.is_correct,
        "score": float(attempt.score_awarded),
        "feedback": attempt.ai_feedback,
        "correct_answer": q.correct_answer,
        "explanation_md": q.explanation_md,
        "created_at": attempt.created_at,
    }


def summary(p: ExamPaper) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "subject": p.subject,
        "count": len(p.items),
        "status": p.status,
        "created_at": p.created_at,
        "submitted_at": p.submitted_at,
        "total_score": float(p.total_score),
        "obtained_score": float(p.obtained_score) if p.obtained_score is not None else None,
    }


async def save(db: AsyncSession, uid: int, data: SaveQuestions):
    subject = data.subject
    if data.knowledge_point_id:
        point = await owned(db, KnowledgePoint, data.knowledge_point_id, uid)
        subject = subject or point.subject
    rows = [
        Question(
            user_id=uid,
            knowledge_point_id=data.knowledge_point_id,
            difficulty=data.difficulty,
            **item.model_dump(),
        )
        for item in data.questions
    ]
    db.add_all(rows)
    await db.flush()
    paper = None
    if data.paper:
        # Split exactly 100 points, distributing the remaining hundredths in order.
        cents, remainder = divmod(10000, len(rows))
        items = [
            {"question_id": q.id, "score": (cents + int(i < remainder)) / 100}
            for i, q in enumerate(rows)
        ]
        paper = ExamPaper(
            user_id=uid, title=data.title, subject=subject, items=items, total_score=100
        )
        db.add(paper)
    await db.commit()
    return {"paper_id": paper.id if paper else None, "questions": [public(q) for q in rows]}


async def bank(db: AsyncSession, uid: int):
    papers = list(
        await db.scalars(
            select(ExamPaper).where(ExamPaper.user_id == uid).order_by(ExamPaper.id.desc())
        )
    )
    reserved = {item["question_id"] for p in papers if p.status == "draft" for item in p.items}
    queries = (
        select(Question, func.count(QuestionAttempt.id))
        .outerjoin(QuestionAttempt, QuestionAttempt.question_id == Question.id)
        .where(Question.user_id == uid)
        .group_by(Question.id)
        .order_by(Question.id.desc())
    )
    return {
        "papers": [summary(p) for p in papers],
        "questions": [
            {**public(q), "attempts": n}
            for q, n in await db.execute(queries)
            if q.id not in reserved
        ],
    }


async def standalone(db: AsyncSession, uid: int, key: int):
    q = await owned(db, Question, key, uid)
    reserved = await db.scalar(
        select(ExamPaper.id)
        .where(
            ExamPaper.user_id == uid,
            ExamPaper.status == "draft",
            ExamPaper.items.contains([{"question_id": key}]),
        )
        .limit(1)
    )
    if reserved:
        raise HTTPException(409, "此题属于未提交的试卷，请先完成整卷")
    return q


async def previous(db: AsyncSession, uid: int, key: int):
    return await db.scalar(
        select(QuestionAttempt)
        .where(
            QuestionAttempt.user_id == uid,
            QuestionAttempt.question_id == key,
        )
        .order_by(QuestionAttempt.id.desc())
        .limit(1)
    )


async def question(db: AsyncSession, uid: int, key: int):
    q = await standalone(db, uid, key)
    attempt = await previous(db, uid, key)
    return {**public(q), "last_result": result(q, attempt) if attempt else None}


async def questions_of(db: AsyncSession, uid: int, paper: ExamPaper):
    ids = [item["question_id"] for item in paper.items]
    rows = {
        q.id: q
        for q in await db.scalars(
            select(Question)
            .where(Question.user_id == uid, Question.id.in_(ids))
            .execution_options(populate_existing=True)
        )
    }
    if not ids or len(rows) != len(ids):
        raise HTTPException(409, "试卷题目已发生变更，请重新组卷")
    return [(rows[i["question_id"]], Decimal(str(i["score"]))) for i in paper.items]


async def detail(db: AsyncSession, uid: int, key: int):
    paper = await owned(db, ExamPaper, key, uid)
    rows = await questions_of(db, uid, paper)
    attempts = {}
    if paper.status == "completed":
        attempts = {
            a.question_id: a
            for a in await db.scalars(
                select(QuestionAttempt).where(
                    QuestionAttempt.user_id == uid, QuestionAttempt.paper_id == key
                )
            )
        }
    return {
        **summary(paper),
        "items": [
            {
                **public(q),
                "score": float(full),
                "result": result(q, attempts[q.id]) if q.id in attempts else None,
            }
            for q, full in rows
        ],
    }
