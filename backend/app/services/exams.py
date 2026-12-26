"""Read-only public exam data. Never infer a new schedule from a previous year."""

from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dates import today
from app.models import ExamInfo, GradSchoolInfo
from app.schemas.exams import ExamFilter, SchoolFilter


def stage_state(stage: dict, day: date) -> str:
    if not stage.get("start"):
        return "unknown"
    if day < date.fromisoformat(stage["start"]):
        return "upcoming"
    if day > date.fromisoformat(stage.get("end") or stage["start"]):
        return "past"
    return "current"


def public_fields(row):
    return {
        column.name: getattr(row, column.name)
        for column in row.__table__.columns
        if column.name != "updated_at"
    }


async def exams(db: AsyncSession, filters: ExamFilter):
    stmt = select(ExamInfo).where(ExamInfo.checked_on.is_not(None))
    if filters.query:
        stmt = stmt.where(
            or_(
                *(
                    k.icontains(filters.query, autoescape=True)
                    for k in (
                        ExamInfo.exam_code,
                        ExamInfo.exam_name,
                        ExamInfo.cycle,
                        ExamInfo.description,
                    )
                )
            )
        )
    day = today()
    items = []
    for row in await db.scalars(stmt.order_by(ExamInfo.exam_code)):
        item = public_fields(row)
        start = row.next_exam_date
        item["timeline"] = [{**stage, "state": stage_state(stage, day)} for stage in row.timeline]
        item["next_exam_date"] = start if start and start >= day else None
        item["days_until"] = (start - day).days if item["next_exam_date"] else None
        items.append(item)
    items.sort(key=lambda i: i["next_exam_date"] or date.max)
    return {"today": day, "items": items}


async def schools(db: AsyncSession, filters: SchoolFilter):
    model = GradSchoolInfo
    stmt = select(model).where(model.checked_on.is_not(None))
    for keyword, cols in [
        (filters.school, (model.school_name, model.college_name)),
        (filters.major, (model.major_name, model.major_code)),
    ]:
        if keyword:
            stmt = stmt.where(or_(*(k.icontains(keyword, autoescape=True) for k in cols)))
    years = (
        await db.scalars(stmt.with_only_columns(model.year).distinct().order_by(model.year.desc()))
    ).all()
    if filters.year:
        stmt = stmt.where(model.year == filters.year)
    total = await db.scalar(stmt.with_only_columns(func.count(model.id)))
    rows = await db.scalars(
        stmt.order_by(
            model.school_name, model.college_name, model.major_code, model.year.desc(), model.id
        )
        .limit(filters.size)
        .offset((filters.page - 1) * filters.size)
    )
    return {"years": years, "total": total, "items": [public_fields(row) for row in rows]}
