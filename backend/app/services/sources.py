"""Resolve source selections once, including recursive scopes, without bypassing ownership."""

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentChunk
from app.rag.retriever import retrieve
from app.schemas.review import Sources
from app.services.library import descendants
from app.services.owned import lock_library


def versions(docs: list[Document]) -> dict[int, datetime]:
    return {doc.id: doc.updated_at for doc in docs}


async def confirm_versions(db: AsyncSession, uid: int, expected: dict[int, datetime]):
    """Reject stale generations without holding database locks during model calls."""
    if not expected:
        return
    await lock_library(db, uid)
    rows = await db.execute(
        select(Document.id, Document.updated_at)
        .where(
            Document.user_id == uid,
            Document.id.in_(expected),
            Document.is_indexed,
            Document.parse_status == "ready",
        )
        .order_by(Document.id)
        .with_for_update()
    )
    if dict(rows.all()) != expected:
        raise HTTPException(409, "生成期间参考资料发生变化，请重新选择并生成")


async def selected(db: AsyncSession, uid: int, scope: Sources) -> list[Document]:
    folders = set()
    for key in set(scope.folder_ids):
        branch = await descendants(db, uid, key)
        if not branch:
            raise HTTPException(404, "选择的目录不存在")
        folders.update(branch)
    ids = set(scope.document_ids)
    stmt = select(Document).where(Document.user_id == uid)
    if not scope.all_library:
        stmt = stmt.where(Document.id.in_(ids) | Document.folder_id.in_(folders))
    docs = list(await db.scalars(stmt.order_by(Document.id)))
    if ids - {d.id for d in docs}:
        raise HTTPException(404, "选择的文档不存在")
    ready = [d for d in docs if d.is_indexed and d.parse_status == "ready"]
    if ids - {d.id for d in ready}:
        raise HTTPException(409, "所选资料尚未就绪，请检查索引状态")
    if (scope.all_library or folders or ids) and not ready:
        raise HTTPException(422, "选定范围没有已就绪资料，请先上传或启用索引")
    return ready


async def passages(
    db: AsyncSession,
    uid: int,
    docs: list[Document],
    focus: str = "",
    *,
    limit_per_doc: int | None = None,
) -> list[dict]:
    if not docs:
        return []
    ids = {d.id: d.file_name for d in docs}
    top = []
    if focus:
        top = await retrieve(db, uid, focus, document_ids=list(ids))
    used = {p["chunk_id"] for p in top}
    stmt = (
        select(
            DocumentChunk.id,
            DocumentChunk.document_id,
            DocumentChunk.page_no,
            DocumentChunk.heading,
            DocumentChunk.content,
        )
        .where(DocumentChunk.user_id == uid, DocumentChunk.document_id.in_(ids))
        .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
    )
    # Limit source excerpts in PostgreSQL. Reading every page of a large
    # library just to discard all but the first few chunks can exhaust memory.
    if limit_per_doc:
        numbered = (
            select(
                DocumentChunk.id,
                func.row_number()
                .over(partition_by=DocumentChunk.document_id, order_by=DocumentChunk.chunk_index)
                .label("position"),
            )
            .where(
                DocumentChunk.user_id == uid,
                DocumentChunk.document_id.in_(ids),
                DocumentChunk.id.not_in(used),
            )
            .subquery()
        )
        stmt = stmt.join(numbered, numbered.c.id == DocumentChunk.id).where(
            numbered.c.position <= limit_per_doc
        )
    for row in await db.execute(stmt):
        doc_id = row.document_id
        if row.id in used:
            continue
        top.append(
            {
                "chunk_id": row.id,
                "document_id": doc_id,
                "file_name": ids[doc_id],
                "page_no": row.page_no,
                "heading": row.heading,
                "snippet": row.content,
            }
        )
    return top


def format_passage(hit: dict) -> str:
    source = hit["file_name"] + (f" 第 {hit['page_no']} 页" if hit["page_no"] else "")
    return f"《{source}》 {hit.get('heading') or ''}\n{hit['snippet']}"


def _sample_keys(keys: list[int], ranked: set[int], capacity: int) -> list[int]:
    """Preserve ranked documents and spread remaining slots over the full scope."""
    if len(keys) <= capacity:
        return keys
    selected = [key for key in keys if key in ranked][:capacity]
    others = [key for key in keys if key not in ranked]
    count = capacity - len(selected)
    if count == 1:
        selected.append(others[-1])
    elif count > 1:
        selected.extend(others[i * (len(others) - 1) // (count - 1)] for i in range(count))
    return selected


def _excerpt(parts: list[tuple[str, str]], allowance: int) -> str:
    result = []
    for label, snippet in parts:
        available = allowance - len(label) - 1
        if available < min(32, len(snippet)):
            break
        if available < len(snippet):
            snippet = snippet[: available - 1] + "…"
        section = label + snippet
        result.append(section)
        allowance -= len(section) + 1
    return "\n".join(result)


def evidence(hits: list[dict], budget: int, *, numbered: bool = False) -> tuple[str, set[int]]:
    """Keep the best hits first and share the prompt across distinct sources.

    Reviews use all passages instead. For a bounded prompt, reserve room for
    each document before adding extra chunks from the same textbook.
    """
    if not hits:
        raise HTTPException(422, "所选资料没有可用正文，请检查解析状态")
    groups: dict[int, list[tuple[str, str]]] = {}
    ranked = set()
    for hit in hits:
        key = hit["document_id"]
        if "rrf_score" in hit:
            ranked.add(key)
        # A Markdown title can be as long as an entire paragraph.
        label = format_passage({**hit, "heading": (hit.get("heading") or "")[:120], "snippet": ""})
        if numbered:
            label = f"文档编号 {key} " + label
        groups.setdefault(key, []).append((label, hit["snippet"]))

    sizes = {k: sum(len(a) + len(b) + 1 for a, b in parts) for k, parts in groups.items()}
    keys = list(groups)
    if sum(sizes.values()) > budget + 1:
        min_space = max(len(parts[0][0]) for parts in groups.values()) + 121
        keys = _sample_keys(keys, ranked, max(1, budget // min_space))

    # Shorter documents release unused space to longer ones. Never return a
    # partial source label or a document number whose text was omitted.
    remaining = budget + 1
    chosen = {}
    for index, key in enumerate(sorted(keys, key=sizes.__getitem__)):
        if section := _excerpt(groups[key], remaining // (len(keys) - index)):
            chosen[key] = section
            remaining -= len(section) + 1
    if not chosen:
        raise HTTPException(422, "资料标题过长，请缩小范围或简化标题")
    return "\n".join(chosen[k] for k in keys if k in chosen), set(chosen)
