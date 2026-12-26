"""Create one isolated PostgreSQL database for an integration or browser test run."""

from contextlib import contextmanager
from uuid import uuid4

from psycopg import sql

from app.core.config import get_settings
from scripts.create_db import admin_connect, create_database


@contextmanager
def temporary_database():
    settings = get_settings()
    if settings.db_host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Integration tests are restricted to a local PostgreSQL instance.")
    name = f"kw_test_{uuid4().hex}"
    assert name != settings.db_name
    database = settings.model_copy(update={"db_name": name})
    with admin_connect(settings) as admin:
        create_database(admin, database)
        try:
            yield database
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
