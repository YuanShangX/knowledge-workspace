"""Create explainable plans using grounded resources, weak points and real schedule capacity."""

import json
from collections import Counter
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.graphs.validated import generate_checked
from app.core.dates import midnight, today
from app.models import StudyPlan, UserProfile, WrongQuestion
from app.schemas.planning import BuildPlan, GeneratedPlan
from app.services import knowledge, plans, sources, tasks
from app.services.owned import owned


async def context(db: AsyncSession, uid: int, data: BuildPlan):
    day = today()
    if data.start_date < day:
        raise HTTPException(422, "请从今天或之后开始安排")
    profile = await db.get(UserProfile, uid)
    minutes = data.daily_minutes or (profile.daily_study_minutes if profile else None)
    if not minutes:
        raise HTTPException(422, "请设置每天可用学习时长")
    goal_date = profile.target_exam_date if profile else None
    previous = None
    if data.replace_plan_id:
        old = await owned(db, StudyPlan, data.replace_plan_id, uid)
        await plans.can_replace(db, uid, old)
        previous = plans.view(old)
        previous["start_date"] = old.start_date.isoformat()
        previous["end_date"] = old.end_date.isoformat()
        previous["created_at"] = old.created_at.isoformat()
    booked = await plans.commitments(db, uid, data)
    capacity = plans.capacities(data, minutes, booked)
    if not any(capacity.values()):
        raise HTTPException(409, "该时段已有待办占满可用时间，请调整日期或可用时长")
    states = [
        {
            k: p[k]
            for k in ("id", "subject", "name", "mastery_score", "practice_count", "wrong_count")
        }
        for p in await knowledge.points(db, uid)
    ]
    states.sort(key=lambda p: (p["mastery_score"] is None, p["mastery_score"], -p["wrong_count"]))
    recent = await db.scalars(
        select(WrongQuestion)
        .where(
            WrongQuestion.user_id == uid,
            WrongQuestion.last_wrong_at >= midnight(day - timedelta(days=6)),
            WrongQuestion.is_mastered.is_(False),
        )
        .order_by(WrongQuestion.wrong_count.desc(), WrongQuestion.last_wrong_at.desc())
        .limit(20)
    )
    errors = [
        {
            "knowledge_point_id": w.knowledge_point_id,
            "error_type": w.error_type,
            "wrong_count": w.wrong_count,
            "question": (w.question_snapshot.get("stem_md") or "")[:240],
        }
        for w in recent
    ]
    snapshot = {
        "date": day.isoformat(),
        "goal": profile.target_exam_type if profile else None,
        "subjects": profile.target_subjects if profile else [],
        "daily_minutes": minutes,
        "exam_date": goal_date.isoformat() if goal_date else None,
        "days_to_exam": (goal_date - day).days if goal_date else None,
        "knowledge": states[:80],
        "recent_errors": errors,
        "history": await tasks.stats(db, uid, None, day),
        "previous": previous,
        "commitments": booked,
        "available_minutes": capacity,
        "focus": data.focus,
        "sources": data.model_dump(include={"document_ids", "folder_ids", "all_library"}),
    }
    docs = await sources.selected(db, uid, data)
    if not docs:
        raise HTTPException(422, "请指定学习计划的参考资料范围")
    focus = " ".join([data.title, data.focus, *[p["name"] for p in states[:5]]])
    hits = await sources.passages(db, uid, docs, focus, limit_per_doc=2)
    excerpts, included = sources.evidence(hits, 15000)
    snapshot["documents"] = [{"id": d.id, "name": d.file_name} for d in docs if d.id in included]
    snapshot["selected_count"] = len(docs)
    await db.commit()
    return snapshot, excerpts, sources.versions(docs)


def check_plan(output: GeneratedPlan, snapshot: dict):
    ids = {p["id"] for p in snapshot["knowledge"]}
    capacity = snapshot["available_minutes"]
    totals = Counter()
    seen = set()
    for item in output.tasks:
        day = item.scheduled_date.isoformat()
        if day not in capacity:
            raise ValueError("任务日期超出计划范围")
        if item.knowledge_point_id and item.knowledge_point_id not in ids:
            raise ValueError("未知知识点编号，请改用 null")
        if (day, item.title) in seen:
            raise ValueError("同一天不能重复安排相同任务")
        seen.add((day, item.title))
        totals[day] += item.estimated_minutes
        if totals[day] > capacity[day]:
            raise ValueError(f"{day} 的任务时长超过 {capacity[day]} 分钟")
    if any(minutes and not totals[day] for day, minutes in capacity.items()):
        raise ValueError("请覆盖所有尚有可用时长的日期")


async def generate(db: AsyncSession, uid: int, data: BuildPlan):
    snapshot = {}
    versions = {}

    async def prepare():
        state, passages, selected_versions = await context(db, uid, data)
        versions.update(selected_versions)
        snapshot.update(state)
        return (
            f"用中文生成{data.plan_scope}学习计划《{data.title}》，目标补充 {data.focus}。"
            "content_md 为简短 Markdown，从二级标题开始，不要重复计划名称，说明学习策略、调整依据和优先级。tasks 为每日可执行清单。"
            "available_minutes 给出每一天扣除已安排任务后的可用分钟数。每个非零日期列出1到3项具体任务，"
            "当天总时长不得超出可用时间。禁止编造资料和知识点编号，知识点不匹配用 null。"
            "保留已完成的学习成果，优先将未完成的 replace 任务结合薄弱点重新安排。"
            "按个人目标、考试日期和历史完成率合理分配，不得虚构不存在的统计，参考教材实际主题。\n"
            + json.dumps(snapshot, ensure_ascii=False)
            + "\n参考资料：\n"
            + passages
        )

    async def persist(output: GeneratedPlan):
        await sources.confirm_versions(db, uid, versions)
        return await plans.save(db, uid, data, snapshot, output)

    return await generate_checked(
        "plan", GeneratedPlan, prepare, lambda output: check_plan(output, snapshot), persist
    )
