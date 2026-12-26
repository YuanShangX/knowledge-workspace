"""Load reviewed official announcements. No network, deletes, or changes to student records."""

import argparse
import asyncio
from pathlib import Path

from pydantic import TypeAdapter
from sqlalchemy import and_, or_
from sqlalchemy.dialects.postgresql import insert

from app.core.dates import today
from app.core.session import close_sessions, session_factory
from app.models import ExamInfo, GradSchoolInfo
from app.schemas.exams import Cohort, Exam

DEFAULT_DIR = Path(__file__).resolve().parents[1] / "data"


def read_catalogue(folder: Path = DEFAULT_DIR) -> tuple[list[dict], list[dict]]:
    exams = []
    programs = []
    for exam in TypeAdapter(list[Exam]).validate_json((folder / "exams.json").read_bytes()):
        row = exam.model_dump(mode="json")
        row.update(checked_on=exam.checked_on, next_exam_date=exam.timeline[2].start)
        exams.append(row)
    for path in sorted((folder / "schools").glob("*.json")):
        for cohort in TypeAdapter(list[Cohort]).validate_json(path.read_bytes()):
            fields = cohort.model_dump(mode="json", exclude={"programs"})
            fields["checked_on"] = cohort.checked_on
            for item in cohort.programs:
                programs.append({**fields, **item.model_dump()})
    for table, records, key in [
        (ExamInfo, exams, "uq_exam_infos_exam_code"),
        (GradSchoolInfo, programs, "uq_grad_school_program"),
    ]:
        unique = next(c for c in table.__table__.constraints if c.name == key)
        seen = set()
        for row in records:
            ident = tuple(row[col.name] for col in unique.columns)
            if ident in seen:
                raise ValueError(f"重复的考试或院校专业记录 {ident}")
            if row["checked_on"] > today():
                raise ValueError(f"核对时间不能晚于今天 {ident}")
            seen.add(ident)
    return exams, programs


async def upsert(db, model, records, key):
    if not records:
        return 0
    table = model.__table__
    query = insert(table)
    fields = {k: query.excluded[k] for k in records[0]}
    changed = or_(*(table.c[k].is_distinct_from(v) for k, v in fields.items()))
    recent = or_(table.c.checked_on.is_(None), table.c.checked_on <= query.excluded.checked_on)
    command = query.on_conflict_do_update(
        constraint=key, set_=fields, where=and_(recent, changed)
    ).returning(table.c.id)
    return len((await db.execute(command, records)).all())


async def import_catalogue(db, folder: Path = DEFAULT_DIR):
    exams, programs = read_catalogue(folder)
    a = await upsert(db, ExamInfo, exams, "uq_exam_infos_exam_code")
    b = await upsert(db, GradSchoolInfo, programs, "uq_grad_school_program")
    return a, b


async def load(folder: Path):
    try:
        async with session_factory().begin() as db:
            counts = await import_catalogue(db, folder)
        print(f"已新增或更新 {counts[0]} 个考试批次，{counts[1]} 条院校专业年度记录。")
    finally:
        await close_sessions()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--check", action="store_true", help="只检查来源、格式与重复项，不写数据库")
    args = parser.parse_args()
    if args.check:
        exams, programs = read_catalogue(args.folder)
        print(f"校验通过，共 {len(exams)} 个考试批次，{len(programs)} 条院校专业年度记录。")
    else:
        asyncio.run(load(args.folder))
