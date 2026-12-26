"""Migrate the SQLAlchemy tables. LangGraph owns its checkpoint tables."""

from logging.config import fileConfig

from alembic import context
from pgvector.sqlalchemy import Vector
from sqlalchemy import create_engine, pool

from app.core.config import get_settings
from app.models import Base

config = context.config
if config.config_file_name and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def include_name(name, type_, parent_names):
    if type_ == "table" and (name == "checkpoints" or name.startswith("checkpoint_")):
        return False
    return True


def render_item(type_, obj, autogen_context):
    if type_ == "type" and isinstance(obj, Vector):
        autogen_context.imports.add("from pgvector.sqlalchemy import Vector")
        return f"Vector({obj.dim})"
    return False


options = {
    "target_metadata": Base.metadata,
    "include_name": include_name,
    "render_item": render_item,
    "compare_type": True,
    "compare_server_default": True,
}


def run_online(connection):
    context.configure(connection=connection, **options)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(dialect_name="postgresql", literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
elif "connection" in config.attributes:
    run_online(config.attributes["connection"])
else:
    engine = create_engine(get_settings().url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        run_online(connection)
