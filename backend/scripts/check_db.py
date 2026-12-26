"""Read-only connectivity and schema checks. Never prints credentials or user data."""

from pathlib import Path

import psycopg
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.config import get_settings
from app.models import Base


def main() -> None:
    settings = get_settings()
    expected = set(Base.metadata.tables)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    head = ScriptDirectory.from_config(config).get_current_head()
    checkpoints = {"checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"}
    with psycopg.connect(settings.conninfo()) as db:
        db.execute("SET TRANSACTION READ ONLY")
        version, role, database = db.execute(
            "SELECT current_setting('server_version'), current_user, current_database()"
        ).fetchone()
        if db.info.server_version < 160000:
            raise SystemExit("PostgreSQL 版本低于 16。")
        extension = db.execute(
            "SELECT extversion FROM pg_extension WHERE extname='vector'"
        ).fetchone()
        if extension is None:
            raise SystemExit("目标数据库未启用 pgvector。")
        print(f"PostgreSQL {version} / pgvector {extension[0]} | {database} | {role}")
        tables = {
            name
            for (name,) in db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        }
        missing = (expected | checkpoints | {"alembic_version"}) - tables
        if missing:
            raise SystemExit("缺少表 " + ", ".join(sorted(missing)))
        actual = db.execute("SELECT version_num FROM alembic_version").fetchone()
        if actual != (head,):
            raise SystemExit(f"数据库版本未到 {head}，请执行 alembic upgrade head。")
        print(f"迁移 {head} | {len(expected)} 张业务表 | {len(checkpoints)} 张 LangGraph 表")
        indexes = {
            row[0]
            for row in db.execute("""
            SELECT idx.relname FROM pg_index i JOIN pg_class idx ON idx.oid = i.indexrelid
            WHERE i.indrelid = 'public.document_chunks'::regclass AND i.indisvalid AND i.indisready
        """)
        }
        required = {"idx_chunks_embedding_hnsw", "idx_chunks_tsv_gin", "idx_chunks_scope"}
        if required - indexes:
            raise SystemExit("缺少有效索引 " + ", ".join(sorted(required - indexes)))
        dimension, chinese = db.execute("""
            SELECT format_type(atttypid,atttypmod),
                   to_tsvector('simple', kw_search_text('操作系统中的死锁条件')) @@ kw_search_query('死锁')
            FROM pg_attribute WHERE attrelid='public.document_chunks'::regclass AND attname='embedding'
        """).fetchone()
        if dimension != "vector(1024)" or not chinese:
            raise SystemExit("向量维数或中文全文检索检查未通过。")
        print(f"{dimension} | HNSW、GIN 和范围索引有效 | 中文短语匹配通过")


if __name__ == "__main__":
    main()
