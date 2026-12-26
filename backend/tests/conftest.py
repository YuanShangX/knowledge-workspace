"""Integration tests use a unique, disposable database, never the project database."""

from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

import psycopg
import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import DatabaseSettings
from app.core.session import create_engine as create_async_engine
from app.core.session import get_session
from app.core.settings import settings
from app.main import app
from scripts.test_database import temporary_database


@pytest.fixture(scope="session")
def test_settings():
    with temporary_database() as database:
        yield database


@pytest.fixture
def blank_database():
    with temporary_database() as database:
        yield database


@contextmanager
def migrated_database(test_settings: DatabaseSettings):
    assert test_settings.db_name.startswith("kw_test_")
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["configure_logger"] = False
    engine = create_engine(test_settings.url(), poolclass=NullPool)
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql("SELECT current_database()").scalar_one()
            == test_settings.db_name
        )
        connection.commit()
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        yield config
    engine.dispose()


@pytest.fixture(scope="session")
def migrations(test_settings: DatabaseSettings):
    with migrated_database(test_settings) as config:
        yield config


@pytest.fixture
def db(test_settings: DatabaseSettings, migrations):
    with psycopg.connect(test_settings.conninfo()) as conn:
        try:
            yield conn
        finally:
            conn.rollback()


@pytest.fixture
def users(db):
    return tuple(
        row[0]
        for row in db.execute(
            "INSERT INTO users(username, password_hash) VALUES ('alice','test'),('bob','test') RETURNING id"
        )
    )


@asynccontextmanager
async def api_client(factory, tmp_path, monkeypatch):
    monkeypatch.setattr(settings(), "storage_root", tmp_path)
    monkeypatch.setattr(app.state, "test_factory", factory, raising=False)

    async def sessions():
        async with factory() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_session, sessions)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test/api/",
        headers={"X-Requested-With": "KnowledgeWorkspace"},
    ) as http:
        yield http


@pytest_asyncio.fixture
async def client(test_settings, migrations, tmp_path, monkeypatch):
    engine = create_async_engine(test_settings)
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            factory = async_sessionmaker(
                conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
            )
            try:
                async with api_client(factory, tmp_path, monkeypatch) as http:
                    yield http
            finally:
                await outer.rollback()
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def committed_client(blank_database, tmp_path, monkeypatch):
    """Background workers and HTTP requests need independent connections and real commits."""
    with migrated_database(blank_database):
        engine = create_async_engine(blank_database)
        try:
            factory = async_sessionmaker(engine, expire_on_commit=False)
            async with api_client(factory, tmp_path, monkeypatch) as http:
                yield http
        finally:
            await engine.dispose()
