import asyncio
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.session import create_engine
from app.models import Document, DocumentChunk, User


def test_async_orm_vector_roundtrip(test_settings, migrations):
    async def run():
        engine = create_engine(test_settings)
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                user = User(username="async_user", password_hash="test")
                session.add(user)
                await session.flush()
                doc = Document(
                    user_id=user.id,
                    file_name="复习资料.md",
                    file_type="md",
                    file_size=40,
                    storage_path="local/note.md",
                )
                session.add(doc)
                await session.flush()
                assert doc.parse_status == "uploaded" and doc.is_indexed
                doc.parse_status = "ready"
                vector = [1.0] + [0.0] * 1023
                chunk = DocumentChunk(
                    user_id=user.id,
                    document_id=doc.id,
                    chunk_index=0,
                    content="测试异步查询",
                    embedding=vector,
                    chunk_metadata={"source": "笔记"},
                )
                session.add(chunk)
                await session.flush()
                session.expunge_all()
                result = await session.scalar(
                    select(DocumentChunk)
                    .order_by(DocumentChunk.embedding.cosine_distance(vector))
                    .limit(1)
                )
                assert result.embedding == vector
                assert result.chunk_metadata == {"source": "笔记"}
                statement = text(
                    (Path(__file__).resolve().parents[1] / "sql" / "hybrid_search.sql").read_text(
                        encoding="utf-8"
                    )
                )
                hits = await session.execute(
                    statement,
                    {
                        "user_id": user.id,
                        "document_id": doc.id,
                        "document_ids": [doc.id],
                        "folder_id": None,
                        "query_text": "异步",
                        "query_embedding": str(vector),
                    },
                )
                hit = hits.mappings().one()
                assert hit["snippet"] == "测试异步查询"
                assert float(hit["rrf_score"]) > 0.03
                await session.rollback()
        finally:
            await engine.dispose()

    asyncio.run(run())
