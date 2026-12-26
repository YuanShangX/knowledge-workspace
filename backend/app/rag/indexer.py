"""One bounded worker per local service. PostgreSQL keeps recoverable job state."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.session import session_factory
from app.core.settings import settings
from app.models import Document, DocumentChunk
from app.services import storage

from .chunker import split
from .embedder import embed
from .parser import parse

log = logging.getLogger(__name__)
_signal: asyncio.Event | None = None


async def notify():
    if _signal is not None:
        _signal.set()


async def claim(factory: async_sessionmaker) -> Document | None:
    async with factory() as db:
        doc = await db.scalar(
            select(Document)
            .where(Document.is_indexed, Document.parse_status == "uploaded", Document.file_size > 0)
            .order_by(Document.updated_at, Document.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if doc:
            doc.parse_status = "parsing"
            doc.error_msg = None
            await db.commit()
        return doc


async def current(db, source: Document, stage: str):
    # A user can switch off indexing, delete the document, or replace a note mid-job.
    return await db.scalar(
        select(Document)
        .where(
            Document.user_id == source.user_id,
            Document.id == source.id,
            Document.storage_path == source.storage_path,
            Document.is_indexed,
            Document.parse_status == stage,
        )
        .with_for_update()
    )


async def process(factory: async_sessionmaker, source: Document):
    uid = source.user_id
    stage = "parsing"
    target = storage.new_path(uid, "parsed", "md")
    committed = False
    try:
        pages = await parse(source)
        chunks = await asyncio.to_thread(split, pages)
        if not chunks:
            raise ValueError("文档没有可供检索的正文，请检查扫描质量")
        output = storage.resolve(uid, target)
        output.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(
            output.write_text, "\n\n".join(p.markdown for p in pages), encoding="utf-8"
        )
        async with factory() as db:
            doc = await current(db, source, stage)
            if not doc:
                return
            doc.parse_status = "indexing"
            if pages[0].number:
                doc.page_count = len(pages)
            await db.commit()
        stage = "indexing"
        vectors = []
        for start in range(0, len(chunks), 4):
            if start and start % 20 == 0:
                async with factory() as db:
                    if not await current(db, source, stage):
                        return
            batch = chunks[start : start + 4]
            vectors.extend(
                await embed(
                    [((chunk.heading or "")[:180] + "\n" + chunk.text).strip() for chunk in batch]
                )
            )
        async with factory() as db:
            doc = await current(db, source, stage)
            if not doc:
                return
            previous = doc.parsed_md_path
            doc.parsed_md_path = target
            await db.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.user_id == uid, DocumentChunk.document_id == doc.id
                )
            )
            for i, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
                db.add(
                    DocumentChunk(
                        user_id=uid,
                        document_id=doc.id,
                        folder_id=doc.folder_id,
                        chunk_index=i,
                        page_no=chunk.page,
                        heading=chunk.heading,
                        content=chunk.text,
                        embedding=vector,
                        chunk_metadata={
                            "file_name": doc.file_name,
                            "parser": chunk.method,
                            "model": settings().embedding_model,
                        },
                    )
                )
                if i % 100 == 99:
                    await db.flush()
            doc.parse_status = "ready"
            await db.commit()
            committed = True
        if previous:
            await asyncio.to_thread(storage.cleanup, uid, [previous])
    except Exception as error:
        log.warning("Document %d failed at %s (%s)", source.id, stage, type(error).__name__)
        async with factory() as db:
            doc = await current(db, source, stage)
            if doc:
                doc.parse_status = "failed"
                if isinstance(error, HTTPException):
                    doc.error_msg = str(error.detail)
                elif isinstance(error, (RuntimeError, ValueError)) and str(error).startswith(
                    ("本地检索", "向量服务", "文档没有")
                ):
                    doc.error_msg = str(error)
                else:
                    doc.error_msg = (
                        "解析或识别失败，请检查文件与 OCR 配置"
                        if stage == "parsing"
                        else "索引构建失败，请检查向量模型与数据库"
                    )
                await db.commit()
    finally:
        if not committed:
            await asyncio.to_thread(storage.cleanup, uid, [target])


async def worker(signal: asyncio.Event):
    factory = session_factory()
    while True:
        try:
            signal.clear()
            doc = await claim(factory)
            if doc:
                await process(factory, doc)
                continue
            with suppress(TimeoutError):
                await asyncio.wait_for(signal.wait(), timeout=5)
        except Exception:
            log.exception("Index queue is unavailable")
            await asyncio.sleep(5)


@asynccontextmanager
async def indexing():
    global _signal
    if not settings().index_worker:
        yield
        return
    async with session_factory()() as db:
        await db.execute(
            update(Document)
            .where(Document.parse_status.in_(["parsing", "indexing"]))
            .values(parse_status="uploaded")
        )
        await db.commit()
    _signal = asyncio.Event()
    task = asyncio.create_task(worker(_signal))
    try:
        yield
    finally:
        _signal = None
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
