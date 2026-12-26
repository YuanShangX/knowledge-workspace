import json

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.graphs.validated import generate_checked
from app.schemas.practice import Batch, Generate, SaveQuestions
from app.services import knowledge, practice, sources


async def quiz(db: AsyncSession, uid: int, data: Generate):
    types = [data.question_types[i % len(data.question_types)] for i in range(data.count)]
    versions = {}

    async def prepare():
        point = None
        if data.knowledge_point_id:
            point = next(
                (p for p in await knowledge.points(db, uid) if p["id"] == data.knowledge_point_id),
                None,
            )
            if point is None:
                raise HTTPException(404, "知识点不存在")
        scope = data
        if not (data.document_ids or data.folder_ids or data.all_library):
            if not point or not point["related_doc_ids"]:
                raise HTTPException(422, "请选择参考资料或有关联资料的知识点")
            scope = data.model_copy(update={"document_ids": point["related_doc_ids"]})
        docs = await sources.selected(db, uid, scope)
        versions.update(sources.versions(docs))
        focus = data.title + " " + (point["name"] if point else data.subject or "")
        hits = await sources.passages(db, uid, docs, focus, limit_per_doc=3)
        evidence, _ = sources.evidence(hits, 24000)
        await db.commit()
        return (
            f"根据以下资料，用中文为《{data.title}》命题。学科 {data.subject or ''}。难度 {data.difficulty}。"
            f"根据学生的知识状态调整切入点：{json.dumps(point, default=str, ensure_ascii=False)}。"
            f"共 {data.count} 题，按此顺序严格逐一生成：{json.dumps(types)}。"
            "题干独立完整，不泄露答案，不含题号。单选和多选的选项只写内容，不附字母，答案用大写字母，如 B 或 ACD。"
            "判断题的答案为正确或错误。判断、简答、计算题的 options 均为空数组。"
            "逐题提供准确参考答案、推导解析及原文出处，主观题还需在解析中明确分项评分要点。数学表达式使用美元符号。\n"
            + evidence
        )

    def validate(batch: Batch):
        if [item.question_type for item in batch.questions] != types:
            raise ValueError(f"题目类型和数量必须依次为 {types}")

    async def persist(batch: Batch):
        await sources.confirm_versions(db, uid, versions)
        return await practice.save(
            db,
            uid,
            SaveQuestions(
                **data.model_dump(
                    include={"title", "subject", "knowledge_point_id", "paper", "difficulty"}
                ),
                questions=batch.questions,
            ),
        )

    return await generate_checked("quiz", Batch, prepare, validate, persist)
