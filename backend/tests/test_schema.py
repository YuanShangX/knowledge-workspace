import psycopg
from alembic import command
from langgraph.checkpoint.base import empty_checkpoint
from langgraph.checkpoint.postgres import PostgresSaver
from sqlalchemy import inspect

from app.models import Base
from scripts.export_schema import SCHEMA_FILE, render_schema
from scripts.setup_checkpoints import setup_checkpoints

BUSINESS_TABLES = set(
    """
    users user_profiles folders documents notes document_chunks pdf_highlights
    chat_sessions chat_messages knowledge_points user_knowledge_states questions
    exam_papers question_attempts wrong_questions homework_submissions homework_grading_items
    study_plans study_tasks focus_sessions exam_infos grad_school_infos
""".split()
)
CHECKPOINT_TABLES = {
    "checkpoints",
    "checkpoint_blobs",
    "checkpoint_writes",
    "checkpoint_migrations",
}


def test_migrations_round_trip(test_settings, migrations):
    conn = migrations.attributes["connection"]
    assert conn.engine.url.database == test_settings.db_name
    assert test_settings.db_name.startswith("kw_test_")
    assert set(Base.metadata.tables) == BUSINESS_TABLES
    setup_checkpoints(test_settings)
    setup_checkpoints(test_settings)
    command.upgrade(migrations, "head")
    command.check(migrations)
    conn.commit()
    command.downgrade(migrations, "base")
    assert set(inspect(conn).get_table_names()) == CHECKPOINT_TABLES | {"alembic_version"}
    assert (
        conn.exec_driver_sql("SELECT 1 FROM pg_extension WHERE extname='vector'").scalar_one() == 1
    )
    conn.commit()
    command.upgrade(migrations, "head")
    assert set(inspect(conn).get_table_names()) == BUSINESS_TABLES | CHECKPOINT_TABLES | {
        "alembic_version"
    }
    conn.commit()
    command.check(migrations)
    conn.commit()


def test_checkpoint_thread_boundaries(test_settings, migrations):
    setup_checkpoints(test_settings)
    chat = {"configurable": {"thread_id": "chat:42", "checkpoint_ns": ""}}
    grade = {"configurable": {"thread_id": "grading:42", "checkpoint_ns": ""}}
    with PostgresSaver.from_conn_string(test_settings.conninfo()) as saver:
        checkpoint = empty_checkpoint()
        checkpoint["channel_values"] = {"message": "只属于伴学会话"}
        saver.put(chat, checkpoint, {}, {})
        assert saver.get(grade) is None
        saver.put(grade, empty_checkpoint(), {}, {})
        assert saver.get(chat)["channel_values"]["message"] == "只属于伴学会话"
        assert "message" not in saver.get(grade)["channel_values"]


def test_sql_export_works_on_blank_database(blank_database):
    script = SCHEMA_FILE.read_text(encoding="utf-8")
    assert script == render_schema()
    with psycopg.connect(blank_database.conninfo(), autocommit=True) as conn:
        conn.execute(script)
        tables = dict(
            conn.execute("""
            SELECT relname, obj_description(oid, 'pg_class') FROM pg_class
            WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
        """)
        )
        assert set(tables) == BUSINESS_TABLES | {"alembic_version"}
        comments = {
            (table, column): description
            for table, column, description in conn.execute("""
            SELECT c.relname, a.attname, col_description(c.oid, a.attnum)
            FROM pg_attribute a JOIN pg_class c ON a.attrelid = c.oid
            WHERE c.relnamespace = 'public'::regnamespace AND c.relkind='r'
                AND a.attnum > 0 AND NOT a.attisdropped
        """)
        }
        for name, table in Base.metadata.tables.items():
            assert tables[name] and tables[name] == table.comment
            for col in table.columns:
                assert col.comment and comments[name, col.name] == col.comment
