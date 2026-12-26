"""Build the pgAdmin/psql bootstrap script from the Alembic history, without credentials."""

from io import StringIO
from pathlib import Path

from alembic import command
from alembic.config import Config

BACKEND = Path(__file__).resolve().parents[1]
SCHEMA_FILE = BACKEND / "sql" / "schema.sql"


def render_schema() -> str:
    buffer = StringIO()
    config = Config(str(BACKEND / "alembic.ini"), output_buffer=buffer)
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head", sql=True)
    header = (
        "-- AI 个性化学习知识工作台 | PostgreSQL 16+ 与 pgvector | UTF-8\n"
        "-- 仅供全新空库初始化，包含 22 张业务表及 Alembic 版本记录。\n"
        "-- 由 python -m scripts.export_schema 生成。已有项目请用 Alembic 增量升级。\n"
        "-- LangGraph 检查点表另由 python -m scripts.setup_checkpoints 管理。\n\n"
    )
    return (
        header + "\n".join(line.rstrip() for line in buffer.getvalue().splitlines()).strip() + "\n"
    )


if __name__ == "__main__":
    SCHEMA_FILE.write_text(render_schema(), encoding="utf-8", newline="\n")
    print(f"已导出 {SCHEMA_FILE.name}")
