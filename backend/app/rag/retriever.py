from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.models import Document, DocumentChunk, Folder
from app.services.owned import owned

from .embedder import embed, rerank

HYBRID = text(
    (Path(__file__).resolve().parents[2] / "sql" / "hybrid_search.sql").read_text(encoding="utf-8")
)


async def retrieve(
    db: AsyncSession,
    uid: int,
    query: str,
    *,
    folder_id: int | None = None,
    document_id: int | None = None,
    document_ids: list[int] | None = None,
    limit: int = 5,
) -> list[dict]:
    if folder_id and document_id:
        raise HTTPException(422, "请选择一个检索范围")
    if folder_id:
        await owned(db, Folder, folder_id, uid)
    if document_id:
        await owned(db, Document, document_id, uid)
    if not query.strip():
        raise HTTPException(422, "请输入检索内容")
    try:
        vector = (await embed([query]))[0]
    except Exception as exc:
        raise HTTPException(503, "检索向量服务不可用，请检查模型配置") from exc
    rows = (
        (
            await db.execute(
                HYBRID,
                {
                    "user_id": uid,
                    "folder_id": folder_id,
                    "document_id": document_id,
                    "document_ids": document_ids,
                    "query_text": query[:800],
                    "query_embedding": str(vector),
                },
            )
        )
        .mappings()
        .all()
    )
    hits = [{**row, "rrf_score": float(row["rrf_score"])} for row in rows]
    if hits and settings().rerank:
        try:
            scores = await rerank(query, [(h["heading"] or "") + "\n" + h["snippet"] for h in hits])
        except Exception as exc:
            raise HTTPException(503, "重排模型不可用，请检查配置或关闭重排") from exc
        for hit, score in zip(hits, scores, strict=True):
            hit["score"] = score
        hits.sort(key=lambda h: h["score"], reverse=True)
    return hits[:limit]


async def read_document(
    db: AsyncSession,
    uid: int,
    document_id: int,
    page_no: int | None = None,
    offset: int = 0,
    limit: int = 5,
) -> list[dict]:
    doc = await owned(db, Document, document_id, uid)
    if not doc.is_indexed or doc.parse_status != "ready":
        return []
    stmt = select(DocumentChunk).where(
        DocumentChunk.user_id == uid, DocumentChunk.document_id == doc.id
    )
    if page_no is not None:
        stmt = stmt.where(DocumentChunk.page_no == page_no)
    chunks = await db.scalars(stmt.order_by(DocumentChunk.chunk_index).offset(offset).limit(limit))
    return [
        {
            "chunk_id": c.id,
            "document_id": document_id,
            "file_name": doc.file_name,
            "page_no": c.page_no,
            "heading": c.heading,
            "snippet": c.content,
        }
        for c in chunks
    ]
